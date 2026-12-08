"""Schema linker: resolves primary table, column ownership, and shortest-path FK joins."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from typing import Any

from app.database.manager import DatabaseSchema, ForeignKeyInfo
from app.nlp.entity_extractor import EntityExtractionResult, ExtractedEntity
from app.nlp.intent_classifier import IntentClassification
from app.nlp.phrase_matcher import MatchedVocabularyItem
from app.nlp.tokenizer import Token


@dataclass
class JoinStep:
    join_type: str  # INNER JOIN | LEFT JOIN
    left_table: str
    left_column: str
    right_table: str
    right_column: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "join_type": self.join_type,
            "left_table": self.left_table,
            "left_column": self.left_column,
            "right_table": self.right_table,
            "right_column": self.right_column,
        }


@dataclass
class SchemaLinkResult:
    primary_table: str | None
    required_tables: list[str]
    joins: list[JoinStep]
    selected_columns: list[str]  # table.column or *
    group_by_columns: list[str]
    order_by: list[dict[str, str]]
    metric_column: str | None = None
    ambiguities: list[dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary_table": self.primary_table,
            "required_tables": self.required_tables,
            "joins": [j.to_dict() for j in self.joins],
            "selected_columns": self.selected_columns,
            "group_by_columns": self.group_by_columns,
            "order_by": self.order_by,
            "metric_column": self.metric_column,
            "ambiguities": self.ambiguities,
            "confidence": round(self.confidence, 3),
        }


def find_join_path(
    source_table: str,
    target_table: str,
    schema: DatabaseSchema,
    preferred_via: set[str] | None = None,
) -> list[tuple[str, str, str, str]]:
    """BFS over foreign-key graph to find shortest join path from source_table to target_table."""
    if source_table == target_table:
        return []

    # Build undirected adjacency list preserving exact FK join columns
    adj: dict[str, list[tuple[str, str, str]]] = {t: [] for t in schema.tables}
    for fk in schema.relationships:
        if fk.from_table in adj and fk.to_table in adj:
            adj[fk.from_table].append((fk.to_table, fk.from_column, fk.to_column))
            adj[fk.to_table].append((fk.from_table, fk.to_column, fk.from_column))

    # BFS collecting all shortest paths so preferred_via can break ties cleanly
    queue: deque[list[tuple[str, str, str, str]]] = deque()
    for nxt, lcol, rcol in adj.get(source_table, []):
        queue.append([(source_table, lcol, nxt, rcol)])

    visited_depth: dict[str, int] = {source_table: 0}
    shortest_paths: list[list[tuple[str, str, str, str]]] = []
    best_len: int | None = None

    while queue:
        path = queue.popleft()
        curr = path[-1][2]
        if best_len is not None and len(path) > best_len:
            break
        if curr == target_table:
            best_len = len(path)
            shortest_paths.append(path)
            continue
        for nxt, lcol, rcol in adj.get(curr, []):
            if nxt in {step[0] for step in path} | {step[2] for step in path}:
                continue
            prev_depth = visited_depth.get(nxt)
            if prev_depth is not None and prev_depth < len(path):
                continue
            visited_depth[nxt] = len(path)
            queue.append(path + [(curr, lcol, nxt, rcol)])

    if not shortest_paths:
        return []
    if preferred_via and len(shortest_paths) > 1:
        for p in shortest_paths:
            nodes = {step[2] for step in p}
            if nodes & preferred_via:
                return p
    return shortest_paths[0]


def link_schema(
    tokens: list[Token],
    matches: list[MatchedVocabularyItem],
    entities: EntityExtractionResult,
    intent: IntentClassification,
    schema: DatabaseSchema,
) -> SchemaLinkResult:
    """Resolve primary table, columns, aggregations, grouping, sorting, and FK joins."""
    if not schema.tables:
        return SchemaLinkResult(
            primary_table=None,
            required_tables=[],
            joins=[],
            selected_columns=[],
            group_by_columns=[],
            order_by=[],
            confidence=0.0,
        )

    # Deduplicate mentioned tables preserving order of appearance
    mentioned_tables: list[str] = []
    for tm in sorted(entities.table_mentions, key=lambda x: x.token_index):
        if tm.table_name not in mentioned_tables:
            mentioned_tables.append(tm.table_name)

    # Also infer tables from column mentions & value mentions if no explicit table was mentioned
    inferred_tables: list[str] = list(mentioned_tables)
    for cm in sorted(entities.column_mentions, key=lambda x: x.token_index):
        if cm.table_name not in inferred_tables:
            inferred_tables.append(cm.table_name)
    for vm in sorted(entities.value_mentions, key=lambda x: x.token_index):
        if vm.table_name not in inferred_tables:
            inferred_tables.append(vm.table_name)

    if not inferred_tables:
        return SchemaLinkResult(
            primary_table=None,
            required_tables=[],
            joins=[],
            selected_columns=[],
            group_by_columns=[],
            order_by=[],
            confidence=0.1,
        )

    # Choose primary table:
    # - If GROUP_BY exists, the table of the grouping entity is primary (e.g. "departments" in "Count students in each department")
    # - Otherwise, the first explicitly mentioned table (or first inferred table)
    primary_table = mentioned_tables[0] if mentioned_tables else inferred_tables[0]

    # Check if a grouping phrase ("in each <entity>", "for each <entity>", "per <entity>", "grouped by <entity>") points to a specific grouping table/column
    group_by_columns: list[str] = []
    if "GROUP_BY" in intent.operations:
        group_tokens = [
            m.end_token_idx for m in matches if m.canonical_operation == "GROUP_BY"
        ]
        for g_idx in group_tokens:
            # Look ahead up to 3 tokens for table or column
            for tm in entities.table_mentions:
                if g_idx < tm.token_index <= g_idx + 3:
                    col = _default_label_column(tm.table_name, schema)
                    if col:
                        full = f"{tm.table_name}.{col}"
                        if full not in group_by_columns:
                            group_by_columns.append(full)
                    primary_table = tm.table_name
            for cm in entities.column_mentions:
                if g_idx < cm.token_index <= g_idx + 3:
                    full = f"{cm.table_name}.{cm.column_name}"
                    if full not in group_by_columns:
                        group_by_columns.append(full)
                    if not mentioned_tables:
                        primary_table = cm.table_name

        # Handle "<entity> wise" (e.g. "department wise", "city wise")
        if not group_by_columns:
            for m in matches:
                if m.canonical_operation == "GROUP_BY":
                    # Look behind 1-2 tokens
                    for tm in entities.table_mentions:
                        if m.start_token_idx - 2 <= tm.end_token_index <= m.start_token_idx:
                            col = _default_label_column(tm.table_name, schema)
                            if col and f"{tm.table_name}.{col}" not in group_by_columns:
                                group_by_columns.append(f"{tm.table_name}.{col}")
                            primary_table = tm.table_name
                    for cm in entities.column_mentions:
                        if m.start_token_idx - 2 <= cm.end_token_index <= m.start_token_idx:
                            full = f"{cm.table_name}.{cm.column_name}"
                            if full not in group_by_columns:
                                group_by_columns.append(full)

        # Fallback: "Show departments with more than 20 students" or "top 5 departments with highest average marks"
        if not group_by_columns and primary_table:
            label_col = _default_label_column(primary_table, schema)
            if label_col:
                group_by_columns.append(f"{primary_table}.{label_col}")

    # Re-resolve column mentions in the context of active tables (e.g., `status` on `students` vs `enrollments`)
    active_table_set = set(inferred_tables)
    resolved_columns: list[ExtractedEntity] = []
    for cm in entities.column_mentions:
        resolved_cm = _rebind_column_to_active_table(cm, primary_table, active_table_set, schema)
        resolved_columns.append(resolved_cm)
    entities.column_mentions = resolved_columns

    # Determine metric column for AVG / SUM / MIN / MAX / RANKING
    metric_column: str | None = None
    numeric_cols = [
        cm for cm in entities.column_mentions
        if _is_numeric_column(cm.table_name, cm.column_name or "", schema)
    ]
    if numeric_cols:
        metric_column = f"{numeric_cols[0].table_name}.{numeric_cols[0].column_name}"
    elif intent.primary_intent in {"AVG", "SUM", "MIN", "MAX"} or intent.has_ranking:
        # Special case: "highest scoring students" / "best performing" -> link marks.marks if exists in schema
        if any(
            m.canonical_operation in {"RANK_DESC", "RANK_ASC"} and "marks" in m.target_mapping.lower()
            for m in matches
        ) and "marks" in schema.tables:
            metric_column = "marks.marks"
            if "marks" not in inferred_tables:
                inferred_tables.append("marks")
        else:
            # Look for a numeric non-ID column in mentioned tables
            for t in inferred_tables:
                for col in schema.tables[t].columns:
                    if _is_numeric_column(t, col.name, schema) and not col.is_primary_key and not col.is_foreign_key:
                        metric_column = f"{t}.{col.name}"
                        break
                if metric_column:
                    break

    # Determine which columns were explicitly requested for projection (SELECT)
    selected_columns: list[str] = []
    explicit_projection_cols = _detect_explicit_projection_columns(tokens, matches, entities, intent)
    for col_ref in explicit_projection_cols:
        if col_ref not in selected_columns:
            selected_columns.append(col_ref)

    # Check if "distinct cities" etc. was requested
    if intent.is_distinct and not selected_columns and entities.column_mentions:
        cm = entities.column_mentions[0]
        selected_columns.append(f"{cm.table_name}.{cm.column_name}")

    # Determine ORDER BY
    order_by: list[dict[str, str]] = []
    if intent.sort_direction:
        if intent.has_ranking and metric_column:
            if "AVG" in intent.operations and group_by_columns:
                order_by.append({"expr": f"AVG({metric_column})", "direction": intent.sort_direction})
            else:
                order_by.append({"expr": metric_column, "direction": intent.sort_direction})
        elif entities.column_mentions:
            target_cm = entities.column_mentions[-1]
            order_by.append({"expr": f"{target_cm.table_name}.{target_cm.column_name}", "direction": intent.sort_direction})
        else:
            label_col = _default_label_column(primary_table, schema)
            if label_col:
                order_by.append({"expr": f"{primary_table}.{label_col}", "direction": intent.sort_direction})

    # Determine required tables & FK JOIN steps
    required_tables: list[str] = [primary_table]
    for t in inferred_tables:
        if t not in required_tables:
            required_tables.append(t)
    for col_ref in selected_columns + group_by_columns:
        t = col_ref.split(".")[0]
        if t in schema.tables and t not in required_tables:
            required_tables.append(t)
    if metric_column:
        mt = metric_column.split(".")[0]
        if mt in schema.tables and mt not in required_tables:
            required_tables.append(mt)

    has_table_exclusion = any(
        m.canonical_operation == "IS_NULL_OR_EXCLUDE"
        and any(
            tm.table_name != primary_table and m.end_token_idx < tm.token_index <= m.end_token_idx + 3
            for tm in entities.table_mentions
        )
        and not any(
            m.end_token_idx < cm.token_index <= m.end_token_idx + 3
            for cm in entities.column_mentions
        )
        for m in matches
    )
    is_left_join_null = ("LEFT_JOIN" in intent.operations) or has_table_exclusion
    preferred_via = set(mentioned_tables)
    joins: list[JoinStep] = []
    joined_so_far: set[str] = {primary_table}

    for target in list(required_tables[1:]):
        if target in joined_so_far:
            continue
        path = find_join_path(primary_table, target, schema, preferred_via=preferred_via)
        if not path:
            continue
        for lt, lc, rt, rc in path:
            if rt not in joined_so_far:
                jtype = "LEFT JOIN" if (is_left_join_null and rt == target) else "INNER JOIN"
                joins.append(
                    JoinStep(
                        join_type=jtype,
                        left_table=lt,
                        left_column=lc,
                        right_table=rt,
                        right_column=rc,
                    )
                )
                joined_so_far.add(rt)
                if rt not in required_tables:
                    required_tables.append(rt)

    # Check if there is an ambiguous join scenario where no disambiguating intermediate table was given
    ambiguities: list[dict[str, Any]] = []
    if len(required_tables) == 2 and not joins:
        ambiguities.append(
            {
                "type": "no_join_path",
                "message": f"No foreign-key relationship path found between '{primary_table}' and '{required_tables[1]}'.",
                "options": required_tables,
            }
        )

    # Compute schema link confidence
    conf = 0.95 if (primary_table and len(required_tables) == len(joined_so_far)) else 0.55
    if any(e.source == "fuzzy" for e in entities.table_mentions + entities.column_mentions):
        conf = min(conf, 0.88)

    return SchemaLinkResult(
        primary_table=primary_table,
        required_tables=required_tables,
        joins=joins,
        selected_columns=selected_columns,
        group_by_columns=group_by_columns,
        order_by=order_by,
        metric_column=metric_column,
        ambiguities=ambiguities,
        confidence=conf,
    )


def _default_label_column(table_name: str, schema: DatabaseSchema) -> str | None:
    t = schema.tables.get(table_name)
    if not t:
        return None
    for col in t.columns:
        if col.name.endswith("_name") or col.name == "name" or col.name == "title":
            return col.name
    for col in t.columns:
        if "TEXT" in col.data_type and not col.is_primary_key:
            return col.name
    return t.primary_keys[0] if t.primary_keys else t.columns[0].name


def _is_numeric_column(table_name: str, col_name: str, schema: DatabaseSchema) -> bool:
    t = schema.tables.get(table_name)
    if not t:
        return False
    for col in t.columns:
        if col.name == col_name:
            return any(k in col.data_type for k in ("INT", "REAL", "FLOAT", "NUM", "DEC", "DOUBLE"))
    return False


def _rebind_column_to_active_table(
    cm: ExtractedEntity,
    primary_table: str,
    active_tables: set[str],
    schema: DatabaseSchema,
) -> ExtractedEntity:
    """If a column name (like `status` or `name`) exists on primary_table, bind it there."""
    cname = cm.column_name or cm.name
    # First check primary_table exact or prefixed match
    pt = schema.tables.get(primary_table)
    if pt:
        for col in pt.columns:
            if col.name.lower() == cname.lower() or col.name.lower() == f"{primary_table[:-1]}_{cname.lower()}":
                return ExtractedEntity(
                    entity_type="column",
                    name=col.name,
                    table_name=primary_table,
                    column_name=col.name,
                    matched_text=cm.matched_text,
                    token_index=cm.token_index,
                    end_token_index=cm.end_token_index,
                    score=cm.score,
                    source=cm.source,
                )
    # Otherwise check other active tables
    for tname in active_tables:
        t = schema.tables.get(tname)
        if not t:
            continue
        for col in t.columns:
            if col.name.lower() == cname.lower():
                return ExtractedEntity(
                    entity_type="column",
                    name=col.name,
                    table_name=tname,
                    column_name=col.name,
                    matched_text=cm.matched_text,
                    token_index=cm.token_index,
                    end_token_index=cm.end_token_index,
                    score=cm.score,
                    source=cm.source,
                )
    return cm


def _detect_explicit_projection_columns(
    tokens: list[Token],
    matches: list[MatchedVocabularyItem],
    entities: EntityExtractionResult,
    intent: IntentClassification,
) -> list[str]:
    """Identify columns explicitly requested as output fields (not just filter/condition columns)."""
    # Find index of first filter/condition trigger word ("where", "with", "whose", "from", "above", "below", etc.)
    filter_start = len(tokens)
    for m in matches:
        if m.category in {"Comparison", "Filtering", "Exclusion", "Pattern matching", "Date expressions"}:
            filter_start = min(filter_start, m.start_token_idx)
        elif m.canonical_operation == "HAVING":
            filter_start = min(filter_start, m.start_token_idx)

    # Also check if query is an aggregation like AVG/MAX/MIN/SUM — handled by primary_intent
    if intent.primary_intent in {"AVG", "SUM", "MIN", "MAX", "COUNT"}:
        return []

    projection_cols: list[str] = []
    for cm in entities.column_mentions:
        if cm.token_index < filter_start:
            # Don't treat "by marks" in "top five students by marks" as the ONLY column if ranking
            if cm.token_index > 0 and tokens[cm.token_index - 1].lower == "by":
                continue
            ref = f"{cm.table_name}.{cm.column_name}"
            if ref not in projection_cols:
                projection_cols.append(ref)
    return projection_cols
