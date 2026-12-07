"""SQLGlot-based AST security validator and read-only enforcement for BRIDGE."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import sqlglot
from sqlglot import exp

from app.core.config import DEFAULT_RESULT_LIMIT, MAX_RESULT_LIMIT
from app.database.manager import DatabaseSchema

FORBIDDEN_EXPRESSION_TYPES = tuple(
    t
    for t in (
        getattr(exp, "Insert", None),
        getattr(exp, "Update", None),
        getattr(exp, "Delete", None),
        getattr(exp, "Drop", None),
        getattr(exp, "Alter", None),
        getattr(exp, "Create", None),
        getattr(exp, "TruncateTable", None),
        getattr(exp, "Command", None),
        getattr(exp, "Pragma", None),
        getattr(exp, "Attach", None),
        getattr(exp, "Detach", None),
        getattr(exp, "Transaction", None),
        getattr(exp, "Commit", None),
        getattr(exp, "Rollback", None),
        getattr(exp, "Merge", None),
        getattr(exp, "Set", None),
    )
    if t is not None
)

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "TRUNCATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "REINDEX",
    "REPLACE",
}


@dataclass
class ValidationResult:
    valid: bool
    sanitized_sql: str
    statement_type: str
    errors: list[str]
    warnings: list[str]
    referenced_tables: list[str]
    referenced_columns: list[str]
    limit_applied: int | None

    def to_dict(self) -> dict[str, Any]:
        return {
            "valid": self.valid,
            "sanitized_sql": self.sanitized_sql,
            "statement_type": self.statement_type,
            "errors": self.errors,
            "warnings": self.warnings,
            "referenced_tables": self.referenced_tables,
            "referenced_columns": self.referenced_columns,
            "limit_applied": self.limit_applied,
        }


class SQLSecurityValidator:
    """Strict AST-level SQLite read-only validator."""

    def validate(
        self,
        sql: str,
        schema: DatabaseSchema | None = None,
        default_limit: int = DEFAULT_RESULT_LIMIT,
    ) -> ValidationResult:
        raw = (sql or "").strip()
        if not raw:
            return ValidationResult(
                valid=False,
                sanitized_sql="",
                statement_type="EMPTY",
                errors=["SQL query is empty."],
                warnings=[],
                referenced_tables=[],
                referenced_columns=[],
                limit_applied=None,
            )

        # Parse using SQLite dialect
        try:
            parsed = sqlglot.parse(raw, read="sqlite")
        except Exception as exc:
            return ValidationResult(
                valid=False,
                sanitized_sql=raw,
                statement_type="PARSE_ERROR",
                errors=[f"SQL syntax error: {exc}"],
                warnings=[],
                referenced_tables=[],
                referenced_columns=[],
                limit_applied=None,
            )

        parsed = [node for node in parsed if node is not None]
        if len(parsed) != 1:
            return ValidationResult(
                valid=False,
                sanitized_sql=raw,
                statement_type="MULTIPLE_STATEMENTS" if len(parsed) > 1 else "EMPTY",
                errors=["Exactly one SQL statement is permitted; multiple statements are blocked."],
                warnings=[],
                referenced_tables=[],
                referenced_columns=[],
                limit_applied=None,
            )

        tree = parsed[0]
        stmt_type = type(tree).__name__.upper()

        # Must be a SELECT / UNION / WITH-SELECT query
        if not isinstance(tree, (exp.Select, exp.Union)):
            return ValidationResult(
                valid=False,
                sanitized_sql=raw,
                statement_type=stmt_type,
                errors=[f"Operation '{stmt_type}' is prohibited. Only read-only SELECT queries are permitted."],
                warnings=[],
                referenced_tables=[],
                referenced_columns=[],
                limit_applied=None,
            )

        # Deep AST walk to detect hidden mutations or commands anywhere
        errors: list[str] = []
        warnings: list[str] = []
        for node in tree.walk():
            if FORBIDDEN_EXPRESSION_TYPES and isinstance(node, FORBIDDEN_EXPRESSION_TYPES):
                errors.append(f"Forbidden SQL expression detected: {type(node).__name__}.")
            if isinstance(node, exp.Anonymous):
                fn_name = (node.name or "").upper()
                if fn_name in {"LOAD_EXTENSION", "FTS3_TOKENIZER", "SQLITE_COMPILEOPTION_GET"}:
                    errors.append(f"Disallowed SQLite function '{fn_name}'.")

        # Secondary keyword check outside string literals (check parsed tokens via sqlglot)
        upper_no_strings = _strip_string_literals(raw).upper()
        for kw in FORBIDDEN_KEYWORDS:
            # Word boundary match
            if f" {kw} " in f" {upper_no_strings} " or upper_no_strings.startswith(f"{kw} "):
                # Allow e.g. column names? Only reject if AST wasn't clean or appears as command
                if kw in {"PRAGMA", "ATTACH", "DETACH", "VACUUM", "REINDEX"}:
                    errors.append(f"Keyword '{kw}' is strictly prohibited.")

        if errors:
            return ValidationResult(
                valid=False,
                sanitized_sql=raw,
                statement_type=stmt_type,
                errors=errors,
                warnings=warnings,
                referenced_tables=[],
                referenced_columns=[],
                limit_applied=None,
            )

        # Collect CTE names and table aliases so schema validation handles aliases accurately
        cte_names: set[str] = set()
        for cte in tree.find_all(exp.CTE):
            if cte.alias_or_name:
                cte_names.add(cte.alias_or_name.lower())

        table_aliases: dict[str, str] = {}
        referenced_tables: list[str] = []
        for tbl in tree.find_all(exp.Table):
            tname = tbl.name
            if not tname:
                continue
            if tname.lower() in cte_names:
                continue
            if tname not in referenced_tables:
                referenced_tables.append(tname)
            alias = tbl.alias_or_name
            if alias:
                table_aliases[alias.lower()] = tname
            table_aliases[tname.lower()] = tname

        # Collect output column aliases (so ORDER BY / HAVING referencing aliases are valid)
        select_aliases: set[str] = set()
        for alias_node in tree.find_all(exp.Alias):
            if alias_node.alias:
                select_aliases.add(alias_node.alias.lower())

        referenced_columns: list[str] = []
        if schema is not None:
            schema_tables_lower = {k.lower(): k for k in schema.tables.keys()}
            for tname in referenced_tables:
                if tname.lower() not in schema_tables_lower:
                    errors.append(f"Table '{tname}' does not exist in active database '{schema.database_name}'.")

            if not errors:
                # Build column lookup per table
                cols_by_table: dict[str, set[str]] = {
                    t.name.lower(): {c.name.lower() for c in t.columns}
                    for t in schema.tables.values()
                }
                all_active_cols: set[str] = set()
                for tname in referenced_tables:
                    all_active_cols |= cols_by_table.get(tname.lower(), set())

                for col in tree.find_all(exp.Column):
                    cname = col.name
                    if not cname or cname == "*":
                        continue
                    q_table = col.table
                    col_ref_str = f"{q_table}.{cname}" if q_table else cname
                    if col_ref_str not in referenced_columns:
                        referenced_columns.append(col_ref_str)

                    if q_table:
                        resolved_table = table_aliases.get(q_table.lower(), q_table)
                        if resolved_table.lower() in cte_names:
                            continue
                        valid_cols = cols_by_table.get(resolved_table.lower())
                        if valid_cols is None:
                            errors.append(f"Unknown table or alias '{q_table}' in column '{col_ref_str}'.")
                        elif cname.lower() not in valid_cols:
                            errors.append(f"Column '{cname}' does not exist on table '{resolved_table}'.")
                    else:
                        if cname.lower() in select_aliases:
                            continue
                        if all_active_cols and cname.lower() not in all_active_cols:
                            errors.append(f"Column '{cname}' does not exist in referenced tables.")

        # Enforce LIMIT on top-level SELECT if absent or excessive
        limit_applied: int | None = None
        if isinstance(tree, exp.Select):
            limit_expr = tree.args.get("limit")
            if limit_expr is None:
                # Don't force LIMIT if it's a single-row aggregate without GROUP BY, or enforce default_limit safely
                is_scalar_agg = (
                    not tree.args.get("group")
                    and any(isinstance(n, (exp.Count, exp.Sum, exp.Avg, exp.Min, exp.Max)) for n in tree.expressions)
                )
                if not is_scalar_agg:
                    tree.set("limit", exp.Limit(expression=exp.Literal.number(default_limit)))
                    limit_applied = default_limit
                    warnings.append(f"Applied safety row limit of {default_limit}.")
            else:
                try:
                    val = int(limit_expr.expression.name)
                    if val > MAX_RESULT_LIMIT:
                        limit_expr.set("expression", exp.Literal.number(MAX_RESULT_LIMIT))
                        limit_applied = MAX_RESULT_LIMIT
                        warnings.append(f"Capped LIMIT to maximum allowed {MAX_RESULT_LIMIT} rows.")
                    else:
                        limit_applied = val
                except Exception:
                    limit_applied = default_limit

        formatted_sql = tree.sql(dialect="sqlite", pretty=True)
        if not formatted_sql.endswith(";"):
            formatted_sql += ";"

        return ValidationResult(
            valid=len(errors) == 0,
            sanitized_sql=formatted_sql,
            statement_type=stmt_type,
            errors=errors,
            warnings=warnings,
            referenced_tables=referenced_tables,
            referenced_columns=referenced_columns,
            limit_applied=limit_applied,
        )


def _strip_string_literals(sql: str) -> str:
    result: list[str] = []
    in_single = False
    in_double = False
    i = 0
    while i < len(sql):
        ch = sql[i]
        if ch == "'" and not in_double:
            in_single = not in_single
            result.append(" ")
        elif ch == '"' and not in_single:
            in_double = not in_double
            result.append(" ")
        elif not in_single and not in_double:
            result.append(ch)
        i += 1
    return "".join(result)
