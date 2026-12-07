"""Schema-aware entity extraction from tokens and matched vocabulary."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.database.manager import DatabaseSchema
from app.nlp.phrase_matcher import MatchedVocabularyItem
from app.nlp.synonyms import best_fuzzy_match
from app.nlp.tokenizer import Token


@dataclass
class ExtractedEntity:
    entity_type: str  # table | column | value
    name: str
    table_name: str
    column_name: str | None = None
    matched_text: str = ""
    token_index: int = 0
    end_token_index: int = 0
    score: float = 1.0
    source: str = "exact"  # exact | alias | categorical_value | fuzzy

    def to_dict(self) -> dict[str, Any]:
        return {
            "entity_type": self.entity_type,
            "name": self.name,
            "table_name": self.table_name,
            "column_name": self.column_name,
            "matched_text": self.matched_text,
            "token_index": self.token_index,
            "end_token_index": self.end_token_index,
            "score": round(self.score, 3),
            "source": self.source,
        }


@dataclass
class EntityExtractionResult:
    table_mentions: list[ExtractedEntity] = field(default_factory=list)
    column_mentions: list[ExtractedEntity] = field(default_factory=list)
    value_mentions: list[ExtractedEntity] = field(default_factory=list)
    ambiguous_candidates: list[dict[str, Any]] = field(default_factory=list)


def extract_entities(
    tokens: list[Token],
    matches: list[MatchedVocabularyItem],
    schema: DatabaseSchema,
    fuzzy_threshold: float = 84.0,
) -> EntityExtractionResult:
    """Extract schema-verified tables, columns, and categorical literal values."""
    result = EntityExtractionResult()

    table_names = list(schema.tables.keys())
    table_lower_map = {t.lower(): t for t in table_names}
    # Also singular forms of table names
    table_singular_map: dict[str, str] = {}
    for t in table_names:
        tl = t.lower()
        table_singular_map[tl] = t
        if tl.endswith("ies"):
            table_singular_map[tl[:-3] + "y"] = t
        elif tl.endswith("s"):
            table_singular_map[tl[:-1]] = t

    # Build column index across active schema
    col_to_tables: dict[str, list[tuple[str, str]]] = {}
    all_column_names: list[str] = []
    for tname, tschema in schema.tables.items():
        for col in tschema.columns:
            cl = col.name.lower()
            col_to_tables.setdefault(cl, []).append((tname, col.name))
            all_column_names.append(col.name)
            # Also register suffix without table prefix e.g. student_name -> name
            if "_" in cl:
                short = cl.split("_", 1)[1]
                col_to_tables.setdefault(short, []).append((tname, col.name))

    consumed_for_entities: set[int] = set()

    # 1. Check matched vocabulary ENTITY_ALIAS and COLUMN_ALIAS against active schema
    for m in matches:
        if m.canonical_operation == "ENTITY_ALIAS":
            target = m.target_mapping.lower()
            if target in table_lower_map:
                actual_table = table_lower_map[target]
                result.table_mentions.append(
                    ExtractedEntity(
                        entity_type="table",
                        name=actual_table,
                        table_name=actual_table,
                        matched_text=m.matched_text,
                        token_index=m.start_token_idx,
                        end_token_index=m.end_token_idx,
                        score=m.confidence,
                        source="exact" if m.matched_text.lower() == actual_table.lower() else "alias",
                    )
                )
                # If the table also has a homonymous column (e.g. marks.marks), register it as a column candidate too
                t_cols = {c.name.lower(): c.name for c in schema.tables[actual_table].columns}
                if target in t_cols:
                    result.column_mentions.append(
                        ExtractedEntity(
                            entity_type="column",
                            name=t_cols[target],
                            table_name=actual_table,
                            column_name=t_cols[target],
                            matched_text=m.matched_text,
                            token_index=m.start_token_idx,
                            end_token_index=m.end_token_idx,
                            score=m.confidence * 0.98,
                            source="exact",
                        )
                    )
                for idx in range(m.start_token_idx, m.end_token_idx + 1):
                    consumed_for_entities.add(idx)

        elif m.canonical_operation == "COLUMN_ALIAS":
            target_col = m.target_mapping.lower()
            hits = col_to_tables.get(target_col, [])
            if hits:
                # Pick first hit here; schema_linker disambiguates using primary table context
                tname, cname = hits[0]
                result.column_mentions.append(
                    ExtractedEntity(
                        entity_type="column",
                        name=cname,
                        table_name=tname,
                        column_name=cname,
                        matched_text=m.matched_text,
                        token_index=m.start_token_idx,
                        end_token_index=m.end_token_idx,
                        score=m.confidence,
                        source="exact" if m.matched_text.lower() == cname.lower() else "alias",
                    )
                )
                for idx in range(m.start_token_idx, m.end_token_idx + 1):
                    consumed_for_entities.add(idx)

    # 2. Direct inspection of active schema tables & columns (for arbitrary uploaded SQLite DBs!)
    for i, tok in enumerate(tokens):
        if i in consumed_for_entities or tok.token_type != "word":
            continue

        # Multiword column match (2-word window e.g. "admission date")
        if i + 1 < len(tokens) and tokens[i + 1].token_type == "word":
            joined = f"{tok.lower}_{tokens[i + 1].lower}"
            if joined in col_to_tables:
                tname, cname = col_to_tables[joined][0]
                result.column_mentions.append(
                    ExtractedEntity(
                        entity_type="column",
                        name=cname,
                        table_name=tname,
                        column_name=cname,
                        matched_text=f"{tok.text} {tokens[i + 1].text}",
                        token_index=i,
                        end_token_index=i + 1,
                        score=0.98,
                        source="exact",
                    )
                )
                consumed_for_entities.update({i, i + 1})
                continue

        if tok.lower in table_singular_map or tok.lemma in table_singular_map:
            actual_table = table_singular_map.get(tok.lower) or table_singular_map[tok.lemma]
            result.table_mentions.append(
                ExtractedEntity(
                    entity_type="table",
                    name=actual_table,
                    table_name=actual_table,
                    matched_text=tok.text,
                    token_index=i,
                    end_token_index=i,
                    score=1.0,
                    source="exact",
                )
            )
            consumed_for_entities.add(i)
            continue

        if tok.lower in col_to_tables or tok.lemma in col_to_tables:
            hits = col_to_tables.get(tok.lower) or col_to_tables[tok.lemma]
            tname, cname = hits[0]
            result.column_mentions.append(
                ExtractedEntity(
                    entity_type="column",
                    name=cname,
                    table_name=tname,
                    column_name=cname,
                    matched_text=tok.text,
                    token_index=i,
                    end_token_index=i,
                    score=0.96,
                    source="exact",
                )
            )
            consumed_for_entities.add(i)
            continue

    # 3. Match categorical values present in the active database (e.g., "Chennai", "Computer Science", "Present")
    categorical_index: list[tuple[str, str, str]] = []  # (lower_val, table, col, actual_val)
    cat_exact_map: dict[str, list[tuple[str, str, str]]] = {}
    for tname, tschema in schema.tables.items():
        for cname, vals in tschema.categorical_values.items():
            for v in vals:
                cat_exact_map.setdefault(v.lower(), []).append((tname, cname, v))
                categorical_index.append((v.lower(), tname, cname))

    # Multi-word categorical values first (e.g. "Computer Science", "Data Science", "On Leave")
    n = len(tokens)
    for window_len in (3, 2):
        for i in range(0, n - window_len + 1):
            if any(tokens[k].token_type in {"number", "date", "operator"} for k in range(i, i + window_len)):
                continue
            phrase = " ".join(tokens[k].lower for k in range(i, i + window_len))
            if phrase in cat_exact_map:
                tname, cname, actual_val = cat_exact_map[phrase][0]
                result.value_mentions.append(
                    ExtractedEntity(
                        entity_type="value",
                        name=actual_val,
                        table_name=tname,
                        column_name=cname,
                        matched_text=" ".join(tokens[k].text for k in range(i, i + window_len)),
                        token_index=i,
                        end_token_index=i + window_len - 1,
                        score=0.99,
                        source="categorical_value",
                    )
                )
                for k in range(i, i + window_len):
                    consumed_for_entities.add(k)

    for i, tok in enumerate(tokens):
        if i in consumed_for_entities:
            continue
        if tok.token_type == "quoted":
            # Check if quoted literal matches a categorical value
            hits = cat_exact_map.get(tok.lower)
            if hits:
                tname, cname, actual_val = hits[0]
                result.value_mentions.append(
                    ExtractedEntity(
                        entity_type="value",
                        name=actual_val,
                        table_name=tname,
                        column_name=cname,
                        matched_text=tok.text,
                        token_index=i,
                        end_token_index=i,
                        score=1.0,
                        source="categorical_value",
                    )
                )
        elif tok.token_type == "word":
            hits = cat_exact_map.get(tok.lower)
            if hits:
                tname, cname, actual_val = hits[0]
                result.value_mentions.append(
                    ExtractedEntity(
                        entity_type="value",
                        name=actual_val,
                        table_name=tname,
                        column_name=cname,
                        matched_text=tok.text,
                        token_index=i,
                        end_token_index=i,
                        score=0.95,
                        source="categorical_value",
                    )
                )
                consumed_for_entities.add(i)

    # 4. Fuzzy fallback against active schema table names, columns, and categorical values
    if not result.table_mentions and not result.column_mentions:
        vocab_matched_indices = set()
        for m in matches:
            for k in range(m.start_token_idx, m.end_token_idx + 1):
                vocab_matched_indices.add(k)

        for i, tok in enumerate(tokens):
            if i in consumed_for_entities or i in vocab_matched_indices or tok.token_type != "word":
                continue
            ftable = best_fuzzy_match(tok.lower, [t.lower() for t in table_names], threshold=fuzzy_threshold)
            if ftable:
                actual_table = table_lower_map[ftable.candidate]
                result.table_mentions.append(
                    ExtractedEntity(
                        entity_type="table",
                        name=actual_table,
                        table_name=actual_table,
                        matched_text=tok.text,
                        token_index=i,
                        end_token_index=i,
                        score=ftable.score / 100.0,
                        source="fuzzy",
                    )
                )
                consumed_for_entities.add(i)

    # Also fuzzy match city/value literals when preceded by "from" or "in"
    for i, tok in enumerate(tokens):
        if tok.lower in {"from", "in"} and i + 1 < len(tokens):
            nxt = tokens[i + 1]
            if nxt.token_type == "word" and nxt.index not in {v.token_index for v in result.value_mentions}:
                if nxt.lower not in table_singular_map and nxt.lower not in col_to_tables and nxt.lower not in {"each", "every", "courses", "departments"}:
                    all_cat_vals = list(cat_exact_map.keys())
                    fval = best_fuzzy_match(nxt.lower, all_cat_vals, threshold=fuzzy_threshold)
                    if fval:
                        tname, cname, actual_val = cat_exact_map[fval.candidate][0]
                        result.value_mentions.append(
                            ExtractedEntity(
                                entity_type="value",
                                name=actual_val,
                                table_name=tname,
                                column_name=cname,
                                matched_text=nxt.text,
                                token_index=i + 1,
                                end_token_index=i + 1,
                                score=fval.score / 100.0,
                                source="fuzzy",
                            )
                        )

    return result
