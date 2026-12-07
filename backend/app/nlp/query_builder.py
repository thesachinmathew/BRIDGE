"""Deterministic Intermediate Representation (IR) and SQLite query builder."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.config import DEFAULT_RESULT_LIMIT
from app.database.manager import DatabaseSchema
from app.nlp.condition_parser import QueryCondition
from app.nlp.intent_classifier import IntentClassification
from app.nlp.schema_linker import JoinStep, SchemaLinkResult


@dataclass
class StructuredQuery:
    operation: str
    entity: str
    fields: list[str]
    joins: list[dict[str, Any]]
    conditions: list[dict[str, Any]]
    group_by: list[str]
    having: list[dict[str, Any]]
    order_by: list[dict[str, str]]
    limit: int | None
    distinct: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "operation": self.operation,
            "entity": self.entity,
            "fields": self.fields,
            "joins": self.joins,
            "conditions": self.conditions,
            "group_by": self.group_by,
            "having": self.having,
            "order_by": self.order_by,
            "limit": self.limit,
            "distinct": self.distinct,
        }


@dataclass
class BuiltSQL:
    structured_query: StructuredQuery
    sql: str
    parameterized_sql: str
    params: list[Any]
    explanation: str
    aliases: dict[str, str] = field(default_factory=dict)


def _assign_aliases(tables: list[str]) -> dict[str, str]:
    aliases: dict[str, str] = {}
    used: set[str] = set()
    for t in tables:
        base = t[0].lower()
        cand = base
        idx = 2
        while cand in used:
            cand = f"{base}{idx}"
            idx += 1
        aliases[t] = cand
        used.add(cand)
    return aliases


def _quote_literal(val: Any) -> str:
    if val is None:
        return "NULL"
    if isinstance(val, (int, float)):
        return str(val)
    escaped = str(val).replace("'", "''")
    return f"'{escaped}'"


def _qualify_expr(expr: str, aliases: dict[str, str]) -> str:
    """Replace table.column references with alias.column safely."""
    out = expr
    # Sort longest table names first so partial matches don't collide
    for tname in sorted(aliases.keys(), key=len, reverse=True):
        alias = aliases[tname]
        out = out.replace(f"{tname}.", f"{alias}.")
    return out


def build_sql_query(
    intent: IntentClassification,
    links: SchemaLinkResult,
    conditions: list[QueryCondition],
    schema: DatabaseSchema,
    default_limit: int = DEFAULT_RESULT_LIMIT,
) -> BuiltSQL:
    """Build deterministic SQLite SQL and English explanation from the structured interpretation."""
    primary = links.primary_table or ""
    all_tables = list(links.required_tables)
    aliases = _assign_aliases(all_tables)
    primary_alias = aliases.get(primary, primary)

    where_conds = [c for c in conditions if c.clause == "WHERE"]
    having_conds = [c for c in conditions if c.clause == "HAVING"]
    group_by_cols = list(links.group_by_columns)

    # Check if computed attendance HAVING requires grouping by primary entity PK
    has_computed_attendance = any("attendance_status" in c.target for c in having_conds)
    if has_computed_attendance and not group_by_cols and primary:
        pk = schema.tables[primary].primary_keys[0] if schema.tables[primary].primary_keys else "student_id"
        group_by_cols = [f"{primary}.{pk}"]

    # Build SELECT expressions
    select_parts: list[str] = []
    ir_fields: list[str] = []

    if intent.primary_intent == "COUNT" and not group_by_cols:
        distinct_kw = "DISTINCT " if intent.is_distinct else ""
        pk = schema.tables[primary].primary_keys[0] if (primary in schema.tables and schema.tables[primary].primary_keys) else "*"
        target = f"{primary_alias}.{pk}" if pk != "*" else "*"
        alias_name = f"total_{primary}"
        select_parts.append(f"COUNT({distinct_kw}{target}) AS {alias_name}")
        ir_fields.append(f"COUNT({primary}.{pk})")
    elif intent.primary_intent in {"AVG", "SUM", "MIN", "MAX"} and not group_by_cols:
        mcol = links.metric_column or _fallback_numeric_col(primary, schema)
        qmcol = _qualify_expr(mcol, aliases) if mcol else "*"
        fn = intent.primary_intent
        alias_name = f"{fn.lower()}_{mcol.split('.')[-1] if mcol else 'value'}"
        select_parts.append(f"ROUND({fn}({qmcol}), 2) AS {alias_name}" if fn == "AVG" else f"{fn}({qmcol}) AS {alias_name}")
        ir_fields.append(f"{fn}({mcol})")
    elif group_by_cols:
        for gb in group_by_cols:
            select_parts.append(_qualify_expr(gb, aliases))
            ir_fields.append(gb)
        if has_computed_attendance:
            # Also show student_name if grouping by student_id
            if primary in schema.tables and any(c.name == "student_name" for c in schema.tables[primary].columns):
                if f"{primary}.student_name" not in group_by_cols:
                    select_parts.append(f"{primary_alias}.student_name")
                    ir_fields.append(f"{primary}.student_name")
            att_expr = _qualify_expr(having_conds[0].target, aliases)
            select_parts.append(f"{att_expr} AS attendance_percentage")
            ir_fields.append("attendance_percentage")
        elif "AVG" in intent.operations and links.metric_column:
            qmcol = _qualify_expr(links.metric_column, aliases)
            select_parts.append(f"ROUND(AVG({qmcol}), 2) AS average_{links.metric_column.split('.')[-1]}")
            ir_fields.append(f"AVG({links.metric_column})")
        elif "SUM" in intent.operations and links.metric_column:
            qmcol = _qualify_expr(links.metric_column, aliases)
            select_parts.append(f"SUM({qmcol}) AS total_{links.metric_column.split('.')[-1]}")
            ir_fields.append(f"SUM({links.metric_column})")
        else:
            # Default grouped metric: count secondary table if present, else count primary
            count_table = next((t for t in all_tables if t != primary), primary)
            pk = schema.tables[count_table].primary_keys[0] if (count_table in schema.tables and schema.tables[count_table].primary_keys) else "*"
            ca = aliases.get(count_table, count_table)
            expr = f"COUNT(DISTINCT {ca}.{pk})" if pk != "*" else "COUNT(*)"
            select_parts.append(f"{expr} AS {count_table}_count")
            ir_fields.append(f"COUNT({count_table}.{pk})")
    elif links.selected_columns:
        for col in links.selected_columns:
            select_parts.append(_qualify_expr(col, aliases))
            ir_fields.append(col)
    else:
        select_parts.append(f"{primary_alias}.*")
        ir_fields.append(f"{primary}.*")
        # If joined with marks/courses/departments and sorted by metric, include metric column if useful
        if intent.has_ranking and links.metric_column and links.metric_column.split(".")[0] != primary:
            qmcol = _qualify_expr(links.metric_column, aliases)
            select_parts.append(qmcol)
            ir_fields.append(links.metric_column)
        elif len(all_tables) > 1 and not any(c.operator == "IS NULL" for c in where_conds):
            # When joining multiple tables (e.g. students + courses) without explicit fields, keep distinct primary rows
            pass

    distinct_sql = "DISTINCT " if (intent.is_distinct or (len(links.joins) > 0 and not group_by_cols and not intent.has_ranking)) else ""
    if intent.primary_intent in {"COUNT", "AVG", "SUM", "MIN", "MAX"} and not group_by_cols:
        distinct_sql = ""

    lines: list[str] = [f"SELECT {distinct_sql}{', '.join(select_parts)}", f"FROM {primary} {primary_alias}"]

    for j in links.joins:
        la = aliases[j.left_table]
        ra = aliases[j.right_table]
        lines.append(f"{j.join_type} {j.right_table} {ra} ON {la}.{j.left_column} = {ra}.{j.right_column}")

    # Build WHERE and HAVING clauses (both formatted literal SQL for display/validation and parameterized SQL for execution)
    params_where: list[Any] = []
    params_having: list[Any] = []

    if where_conds:
        disp_parts: list[str] = []
        param_parts: list[str] = []
        for idx, c in enumerate(where_conds):
            qtarget = _qualify_expr(c.target, aliases)
            d_frag, p_frag, p_vals = _format_condition(qtarget, c)
            if idx > 0:
                disp_parts.append(f"{c.conjunction} {d_frag}")
                param_parts.append(f"{c.conjunction} {p_frag}")
            else:
                disp_parts.append(d_frag)
                param_parts.append(p_frag)
            params_where.extend(p_vals)
        lines.append("WHERE " + " ".join(disp_parts))

    if group_by_cols:
        q_gb = [_qualify_expr(g, aliases) for g in group_by_cols]
        lines.append("GROUP BY " + ", ".join(q_gb))

    if having_conds:
        disp_h: list[str] = []
        for idx, c in enumerate(having_conds):
            qtarget = _qualify_expr(c.target, aliases)
            d_frag, _, p_vals = _format_condition(qtarget, c)
            if idx > 0:
                disp_h.append(f"{c.conjunction} {d_frag}")
            else:
                disp_h.append(d_frag)
            params_having.extend(p_vals)
        lines.append("HAVING " + " ".join(disp_h))

    if links.order_by:
        ob_parts = [f"{_qualify_expr(o['expr'], aliases)} {o['direction']}" for o in links.order_by]
        lines.append("ORDER BY " + ", ".join(ob_parts))

    # Result limit
    is_scalar_agg = intent.primary_intent in {"COUNT", "AVG", "SUM", "MIN", "MAX"} and not group_by_cols
    limit_val = intent.limit_value if intent.limit_value is not None else (None if is_scalar_agg else default_limit)
    if limit_val is not None:
        lines.append(f"LIMIT {limit_val}")

    display_sql = "\n".join(lines) + ";"

    # Build parameterized version identically
    param_lines = list(lines)
    if where_conds:
        where_idx = next(i for i, l in enumerate(param_lines) if l.startswith("WHERE "))
        p_parts = []
        for idx, c in enumerate(where_conds):
            qtarget = _qualify_expr(c.target, aliases)
            _, p_frag, _ = _format_condition(qtarget, c)
            p_parts.append(f"{c.conjunction} {p_frag}" if idx > 0 else p_frag)
        param_lines[where_idx] = "WHERE " + " ".join(p_parts)

    if having_conds:
        hav_idx = next(i for i, l in enumerate(param_lines) if l.startswith("HAVING "))
        p_h = []
        for idx, c in enumerate(having_conds):
            qtarget = _qualify_expr(c.target, aliases)
            _, p_frag, _ = _format_condition(qtarget, c)
            p_h.append(f"{c.conjunction} {p_frag}" if idx > 0 else p_frag)
        param_lines[hav_idx] = "HAVING " + " ".join(p_h)

    parameterized_sql = "\n".join(param_lines) + ";"
    all_params = params_where + params_having

    ir = StructuredQuery(
        operation=intent.primary_intent,
        entity=primary,
        fields=ir_fields,
        joins=[j.to_dict() for j in links.joins],
        conditions=[c.to_dict() for c in where_conds],
        group_by=group_by_cols,
        having=[c.to_dict() for c in having_conds],
        order_by=links.order_by,
        limit=limit_val,
        distinct=bool(distinct_sql),
    )

    explanation = _build_deterministic_explanation(ir)
    return BuiltSQL(
        structured_query=ir,
        sql=display_sql,
        parameterized_sql=parameterized_sql,
        params=all_params,
        explanation=explanation,
        aliases=aliases,
    )


def _format_condition(qtarget: str, c: QueryCondition) -> tuple[str, str, list[Any]]:
    if c.operator in {"IS NULL", "IS NOT NULL"}:
        frag = f"{qtarget} {c.operator}"
        return frag, frag, []
    if c.operator == "BETWEEN":
        d_frag = f"{qtarget} BETWEEN {_quote_literal(c.value)} AND {_quote_literal(c.value_end)}"
        p_frag = f"{qtarget} BETWEEN ? AND ?"
        return d_frag, p_frag, [c.value, c.value_end]
    if c.operator == "LIKE":
        d_frag = f"{qtarget} LIKE {_quote_literal(c.value)}"
        p_frag = f"{qtarget} LIKE ?"
        return d_frag, p_frag, [c.value]
    d_frag = f"{qtarget} {c.operator} {_quote_literal(c.value)}"
    p_frag = f"{qtarget} {c.operator} ?"
    return d_frag, p_frag, [c.value]


def _fallback_numeric_col(table_name: str, schema: DatabaseSchema) -> str | None:
    t = schema.tables.get(table_name)
    if not t:
        return None
    for c in t.columns:
        if any(k in c.data_type for k in ("INT", "REAL", "NUM")) and not c.is_primary_key and not c.is_foreign_key:
            return f"{table_name}.{c.name}"
    return f"{table_name}.{t.columns[0].name}" if t.columns else None


def _build_deterministic_explanation(ir: StructuredQuery) -> str:
    parts: list[str] = []
    op_map = {
        "SELECT": "retrieved records",
        "COUNT": "counted matching records",
        "AVG": "calculated the average value",
        "SUM": "computed the total sum",
        "MIN": "found the minimum value",
        "MAX": "found the maximum value",
    }
    action_desc = op_map.get(ir.operation, "processed a query")
    parts.append(f"The deterministic engine {action_desc} from the {ir.entity} table")

    if ir.joins:
        joined_names = [f"{j['right_table']} ({j['join_type']})" for j in ir.joins]
        parts.append(f"joined with {', '.join(joined_names)} using foreign-key relationships")

    if ir.conditions:
        cond_descs = []
        for c in ir.conditions:
            if c["operator"] in {"IS NULL", "IS NOT NULL"}:
                cond_descs.append(f"{c['target']} {c['operator']}")
            elif c["operator"] == "BETWEEN":
                cond_descs.append(f"{c['target']} BETWEEN {c['value']} AND {c['value_end']}")
            else:
                cond_descs.append(f"{c['target']} {c['operator']} {c['value']}")
        parts.append("filtered by " + " AND ".join(cond_descs))
    else:
        parts.append("with no additional row filters applied")

    if ir.group_by:
        parts.append(f"grouped by {', '.join(ir.group_by)}")

    if ir.having:
        hav_descs = [f"{h['target']} {h['operator']} {h['value']}" for h in ir.having]
        parts.append("and post-filtered by " + ", ".join(hav_descs))

    if ir.order_by:
        ord_descs = [f"{o['expr']} ({o['direction']})" for o in ir.order_by]
        parts.append(f"sorted by {', '.join(ord_descs)}")

    sentence = ", ".join(parts) + "."
    if ir.limit is not None:
        sentence += f" Results were limited to {ir.limit} rows."
    return sentence
