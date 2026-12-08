"""Condition parser for WHERE, HAVING, BETWEEN, LIKE, NULL, Date, and computed expressions."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.database.manager import DatabaseSchema
from app.nlp.entity_extractor import EntityExtractionResult
from app.nlp.intent_classifier import IntentClassification
from app.nlp.phrase_matcher import MatchedVocabularyItem
from app.nlp.schema_linker import SchemaLinkResult
from app.nlp.tokenizer import Token


@dataclass
class QueryCondition:
    target: str  # table.column or aggregate expression like COUNT(students.student_id)
    operator: str  # =, !=, >, <, >=, <=, BETWEEN, LIKE, IS NULL, IS NOT NULL, COMPUTED_ATTENDANCE_LT
    value: Any = None
    value_end: Any = None
    conjunction: str = "AND"
    clause: str = "WHERE"  # WHERE | HAVING
    raw_phrase: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "target": self.target,
            "operator": self.operator,
            "value": self.value,
            "value_end": self.value_end,
            "conjunction": self.conjunction,
            "clause": self.clause,
            "raw_phrase": self.raw_phrase,
        }


OP_CANONICAL_MAP = {
    "OP_GT": ">",
    "OP_LT": "<",
    "OP_GTE": ">=",
    "OP_LTE": "<=",
    "OP_EQ": "=",
    "OP_NEQ": "!=",
    "EXCLUDE": "!=",
    "DATE_AFTER": ">",
    "DATE_BEFORE": "<",
}


def parse_conditions(
    tokens: list[Token],
    matches: list[MatchedVocabularyItem],
    entities: EntityExtractionResult,
    intent: IntentClassification,
    links: SchemaLinkResult,
    schema: DatabaseSchema,
) -> list[QueryCondition]:
    """Extract structured WHERE and HAVING conditions from tokens, vocabulary matches, and schema links."""
    conditions: list[QueryCondition] = []
    used_value_tokens: set[int] = set()

    # 1. LEFT JOIN + IS NULL pattern: "students who have no enrollments" / "students without enrollments"
    if any(j.join_type == "LEFT JOIN" for j in links.joins):
        for j in links.joins:
            if j.join_type == "LEFT JOIN":
                rt_schema = schema.tables.get(j.right_table)
                pk = rt_schema.primary_keys[0] if (rt_schema and rt_schema.primary_keys) else j.right_column
                conditions.append(
                    QueryCondition(
                        target=f"{j.right_table}.{pk}",
                        operator="IS NULL",
                        clause="WHERE",
                        raw_phrase="left join exclusion",
                    )
                )

    # 2. Direct NULL checks: "without an email", "missing email", "with email"
    for m in matches:
        if m.canonical_operation in {"IS_NULL", "IS_NULL_OR_EXCLUDE", "IS_NOT_NULL"}:
            op = "IS NOT NULL" if m.canonical_operation == "IS_NOT_NULL" else "IS NULL"
            # Look ahead 1-3 tokens for a column mention
            col_hit = _nearest_column_after(m.end_token_idx, entities, max_dist=3)
            if col_hit:
                conditions.append(
                    QueryCondition(
                        target=f"{col_hit.table_name}.{col_hit.column_name}",
                        operator=op,
                        clause="WHERE",
                        raw_phrase=f"{m.matched_text} {col_hit.matched_text}",
                    )
                )

    # 3. Pattern matching: LIKE ('starting with A', 'ending with X', 'containing Y')
    for m in matches:
        if m.canonical_operation in {"LIKE_PREFIX", "LIKE_SUFFIX", "LIKE_CONTAINS"}:
            val_tok = _next_literal_token(tokens, m.end_token_idx)
            if val_tok is not None:
                used_value_tokens.add(val_tok.index)
                col_hit = _nearest_column_before(m.start_token_idx, entities, max_dist=4)
                if not col_hit and links.primary_table:
                    col_name = _default_text_col(links.primary_table, schema)
                    target = f"{links.primary_table}.{col_name}"
                elif col_hit:
                    target = f"{col_hit.table_name}.{col_hit.column_name}"
                else:
                    continue

                if m.canonical_operation == "LIKE_PREFIX":
                    pat = f"{val_tok.text}%"
                elif m.canonical_operation == "LIKE_SUFFIX":
                    pat = f"%{val_tok.text}"
                else:
                    pat = f"%{val_tok.text}%"

                conditions.append(
                    QueryCondition(
                        target=target,
                        operator="LIKE",
                        value=pat,
                        clause="WHERE",
                        raw_phrase=f"{m.matched_text} {val_tok.text}",
                    )
                )

    # 4. BETWEEN ranges: "between 18 and 25"
    for m in matches:
        if m.canonical_operation == "OP_BETWEEN":
            nums_or_dates = []
            for idx in range(m.end_token_idx + 1, min(len(tokens), m.end_token_idx + 6)):
                if tokens[idx].token_type in {"number", "date"}:
                    nums_or_dates.append(tokens[idx])
            if len(nums_or_dates) >= 2:
                v1 = _coerce_token_value(nums_or_dates[0])
                v2 = _coerce_token_value(nums_or_dates[1])
                used_value_tokens.update({nums_or_dates[0].index, nums_or_dates[1].index})
                col_hit = _nearest_column_before(m.start_token_idx, entities, max_dist=5)
                if col_hit:
                    target = f"{col_hit.table_name}.{col_hit.column_name}"
                else:
                    # Infer age if values are 15..35 and students is active, else marks or date
                    target = _infer_range_column(v1, v2, links, schema)
                if target:
                    conditions.append(
                        QueryCondition(
                            target=target,
                            operator="BETWEEN",
                            value=v1,
                            value_end=v2,
                            clause="WHERE",
                            raw_phrase=f"between {v1} and {v2}",
                        )
                    )

    # 5. Numeric & Date comparisons (>, <, >=, <=, =, !=) AND HAVING counts
    for m in matches:
        op = OP_CANONICAL_MAP.get(m.canonical_operation)
        if not op:
            continue
        # Skip plain "is"/"from" when handled by categorical literal or null check
        if m.matched_text.lower() in {"is", "from"}:
            continue

        val_tok = _next_numeric_or_date_token(tokens, m.end_token_idx, max_dist=3)
        if val_tok is None or val_tok.index in used_value_tokens:
            continue
        used_value_tokens.add(val_tok.index)
        val = _coerce_token_value(val_tok)

        # Check if token immediately after value is a table being counted (HAVING COUNT > N)
        # e.g. "departments with more than 20 students"
        if links.group_by_columns and val_tok.index + 1 < len(tokens):
            nxt = tokens[val_tok.index + 1]
            counted_table = _match_table_by_token(nxt, schema)
            if counted_table and counted_table != links.primary_table:
                pk = schema.tables[counted_table].primary_keys[0]
                conditions.append(
                    QueryCondition(
                        target=f"COUNT(DISTINCT {counted_table}.{pk})",
                        operator=op,
                        value=val,
                        clause="HAVING",
                        raw_phrase=f"{m.matched_text} {val} {nxt.text}",
                    )
                )
                continue

        # Check for "attendance below 75" when attendance table uses attendance_status
        col_before = _nearest_column_before(m.start_token_idx, entities, max_dist=4)
        col_after = _nearest_column_after(val_tok.index, entities, max_dist=2)
        att_mentioned = any(
            tm.table_name == "attendance" and m.start_token_idx - 3 <= tm.end_token_index <= m.start_token_idx
            for tm in entities.table_mentions
        )
        if att_mentioned and "attendance" in schema.tables:
            att_cols = {c.name for c in schema.tables["attendance"].columns}
            if "attendance_status" in att_cols and "attendance_percentage" not in att_cols:
                conditions.append(
                    QueryCondition(
                        target="ROUND(100.0 * SUM(CASE WHEN attendance.attendance_status = 'Present' THEN 1 ELSE 0 END) / COUNT(attendance.attendance_id), 2)",
                        operator=op,
                        value=val,
                        clause="HAVING",
                        raw_phrase=f"attendance {m.matched_text} {val}",
                    )
                )
                continue

        # Date filter: "admitted after 2023" -> year-only number becomes '2023-12-31' or '2023-01-01'
        if m.canonical_operation in {"DATE_AFTER", "DATE_BEFORE"}:
            date_col = _find_date_column(col_before, col_after, links, schema)
            if date_col:
                if isinstance(val, (int, float)) and 1900 <= int(val) <= 2100:
                    val = f"{int(val)}-12-31" if op == ">" else f"{int(val)}-01-01"
                conditions.append(
                    QueryCondition(
                        target=date_col,
                        operator=op,
                        value=str(val),
                        clause="WHERE",
                        raw_phrase=f"{m.matched_text} {val}",
                    )
                )
                continue

        # Standard column comparison
        chosen_col = col_after or col_before
        if chosen_col:
            target = f"{chosen_col.table_name}.{chosen_col.column_name}"
        else:
            target = _infer_numeric_column(m, val, tokens, links, schema)

        if target:
            # Check if user explicitly said "age" / "years" -> bind to age
            if val_tok.index + 1 < len(tokens) and tokens[val_tok.index + 1].lower in {"year", "years"}:
                if links.primary_table and "age" in {c.name for c in schema.tables[links.primary_table].columns}:
                    target = f"{links.primary_table}.age"
            conditions.append(
                QueryCondition(
                    target=target,
                    operator=op,
                    value=val,
                    clause="WHERE",
                    raw_phrase=f"{m.matched_text} {val}",
                )
            )

    # 6. Symbolic operators typed directly (e.g., "marks > 80", "age >= 21")
    for idx, tok in enumerate(tokens):
        if tok.token_type == "operator" and idx + 1 < len(tokens):
            val_tok = tokens[idx + 1]
            if val_tok.index in used_value_tokens:
                continue
            if val_tok.token_type in {"number", "date", "word", "quoted"}:
                col_hit = _nearest_column_before(idx, entities, max_dist=2)
                if col_hit:
                    used_value_tokens.add(val_tok.index)
                    conditions.append(
                        QueryCondition(
                            target=f"{col_hit.table_name}.{col_hit.column_name}",
                            operator="=" if tok.text == "=" else ("!=" if tok.text == "<>" else tok.text),
                            value=_coerce_token_value(val_tok),
                            clause="WHERE",
                            raw_phrase=f"{col_hit.column_name} {tok.text} {val_tok.text}",
                        )
                    )

    # 7. Categorical value mentions (e.g., "from Chennai", "in Computer Science", "Active")
    for vm in entities.value_mentions:
        if vm.token_index in used_value_tokens:
            continue
        # Check for preceding negation ("excluding Chennai", "not Chennai", "except Chennai")
        negated = any(
            tokens[k].lower in {"not", "excluding", "except"}
            for k in range(max(0, vm.token_index - 2), vm.token_index)
        )
        conditions.append(
            QueryCondition(
                target=f"{vm.table_name}.{vm.column_name}",
                operator="!=" if negated else "=",
                value=vm.name,
                clause="WHERE",
                raw_phrase=vm.matched_text,
            )
        )
        used_value_tokens.add(vm.token_index)

    # Assign conjunctions (OR if "or" appears immediately before the condition's phrase)
    for i in range(1, len(conditions)):
        # Check token gap between conditions
        if any(t.lower == "or" for t in tokens):
            # Look for "or" right before the second condition's raw_phrase start word
            first_word = conditions[i].raw_phrase.split()[0].lower() if conditions[i].raw_phrase else ""
            for k, t in enumerate(tokens[:-1]):
                if t.lower == "or" and tokens[k + 1].lower == first_word:
                    conditions[i].conjunction = "OR"
                    break

    return conditions


def _nearest_column_before(idx: int, entities: EntityExtractionResult, max_dist: int = 4):
    best = None
    best_dist = max_dist + 1
    for cm in entities.column_mentions:
        if cm.end_token_index < idx:
            dist = idx - cm.end_token_index
            if dist < best_dist:
                best = cm
                best_dist = dist
    return best


def _nearest_column_after(idx: int, entities: EntityExtractionResult, max_dist: int = 3):
    best = None
    best_dist = max_dist + 1
    for cm in entities.column_mentions:
        if cm.token_index > idx:
            dist = cm.token_index - idx
            if dist < best_dist:
                best = cm
                best_dist = dist
    return best


def _next_numeric_or_date_token(tokens: list[Token], idx: int, max_dist: int = 3) -> Token | None:
    for k in range(idx + 1, min(len(tokens), idx + max_dist + 1)):
        if tokens[k].token_type in {"number", "date"}:
            return tokens[k]
    return None


def _next_literal_token(tokens: list[Token], idx: int) -> Token | None:
    for k in range(idx + 1, min(len(tokens), idx + 3)):
        if tokens[k].token_type in {"word", "quoted", "number"} and tokens[k].lower not in {"the", "a", "an", "letter"}:
            return tokens[k]
    return None


def _coerce_token_value(tok: Token) -> Any:
    if tok.token_type == "number":
        return int(tok.text) if "." not in tok.text else float(tok.text)
    return tok.text


def _default_text_col(table_name: str, schema: DatabaseSchema) -> str:
    t = schema.tables[table_name]
    for c in t.columns:
        if c.name.endswith("_name") or c.name == "name":
            return c.name
    for c in t.columns:
        if "TEXT" in c.data_type:
            return c.name
    return t.columns[0].name


def _match_table_by_token(tok: Token, schema: DatabaseSchema) -> str | None:
    for tname in schema.tables:
        if tok.lower == tname.lower() or tok.lemma == tname.lower().rstrip("s"):
            return tname
    return None


def _find_date_column(col_before, col_after, links: SchemaLinkResult, schema: DatabaseSchema) -> str | None:
    for candidate in (col_before, col_after):
        if candidate and "date" in (candidate.column_name or "").lower():
            return f"{candidate.table_name}.{candidate.column_name}"
    for t in links.required_tables:
        for col in schema.tables[t].columns:
            if "date" in col.name.lower():
                return f"{t}.{col.name}"
    return None


def _infer_range_column(v1: Any, v2: Any, links: SchemaLinkResult, schema: DatabaseSchema) -> str | None:
    if isinstance(v1, str) and "-" in v1:
        return _find_date_column(None, None, links, schema)
    if links.primary_table:
        cols = {c.name for c in schema.tables[links.primary_table].columns}
        if isinstance(v1, (int, float)) and 15 <= v1 <= 35 and "age" in cols:
            return f"{links.primary_table}.age"
    for t in links.required_tables:
        for c in schema.tables[t].columns:
            if any(k in c.data_type for k in ("INT", "REAL", "NUM")) and not c.is_primary_key and not c.is_foreign_key:
                return f"{t}.{c.name}"
    return None


def _infer_numeric_column(
    m: MatchedVocabularyItem,
    val: Any,
    tokens: list[Token],
    links: SchemaLinkResult,
    schema: DatabaseSchema,
) -> str | None:
    # "younger than 22" / "older than 21" -> age
    if any(w in m.matched_text.lower() for w in ("younger", "older")):
        for t in links.required_tables:
            if "age" in {c.name for c in schema.tables[t].columns}:
                return f"{t}.age"
    for t in links.required_tables:
        for c in schema.tables[t].columns:
            if any(k in c.data_type for k in ("INT", "REAL", "NUM")) and not c.is_primary_key and not c.is_foreign_key:
                return f"{t}.{c.name}"
    return None
