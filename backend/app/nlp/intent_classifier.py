"""Rule-based multi-operation intent classifier."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.nlp.phrase_matcher import MatchedVocabularyItem
from app.nlp.tokenizer import Token


@dataclass
class IntentClassification:
    primary_intent: str  # SELECT | COUNT | SUM | AVG | MIN | MAX | UNSAFE | UNKNOWN
    operations: list[str]
    is_distinct: bool = False
    has_ranking: bool = False
    sort_direction: str | None = None
    limit_value: int | None = None
    unsafe_detected: bool = False
    unsafe_terms: list[str] = field(default_factory=list)
    ambiguous_terms: list[str] = field(default_factory=list)
    confidence: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return {
            "primary_intent": self.primary_intent,
            "operations": self.operations,
            "is_distinct": self.is_distinct,
            "has_ranking": self.has_ranking,
            "sort_direction": self.sort_direction,
            "limit_value": self.limit_value,
            "unsafe_detected": self.unsafe_detected,
            "unsafe_terms": self.unsafe_terms,
            "ambiguous_terms": self.ambiguous_terms,
            "confidence": round(self.confidence, 3),
        }


def classify_intent(
    tokens: list[Token],
    matches: list[MatchedVocabularyItem],
) -> IntentClassification:
    """Classify primary intent and combinable SQL operations from matched vocabulary & token structure."""
    canonicals = [m.canonical_operation for m in matches]
    ops: list[str] = []

    def add_op(op: str) -> None:
        if op not in ops:
            ops.append(op)

    # 1. Safety guard: detect destructive / mutation intent immediately
    unsafe_items = [m.matched_text for m in matches if m.canonical_operation == "UNSAFE_ACTION"]
    # Also inspect raw tokens for SQL mutation verbs even if not matched
    for tok in tokens:
        if tok.lower in {"insert", "update", "delete", "drop", "alter", "truncate", "create", "attach", "detach", "pragma"}:
            if tok.text not in unsafe_items:
                unsafe_items.append(tok.text)

    if unsafe_items:
        return IntentClassification(
            primary_intent="UNSAFE",
            operations=["REJECT"],
            unsafe_detected=True,
            unsafe_terms=unsafe_items,
            confidence=1.0,
        )

    ambiguous_terms = [m.matched_text for m in matches if m.canonical_operation == "AMBIGUOUS_TIME"]

    # 2. Primary aggregation vs retrieval
    primary = "SELECT"
    has_count = "COUNT" in canonicals
    has_sum = "SUM" in canonicals
    has_avg = "AVG" in canonicals
    has_max = "MAX" in canonicals
    has_min = "MIN" in canonicals
    has_rank_desc = "RANK_DESC" in canonicals or "RANK_AVG_DESC" in canonicals
    has_rank_asc = "RANK_ASC" in canonicals or "RANK_AVG_ASC" in canonicals

    # Disambiguate "total" -> COUNT if followed by entity ("count total students"), SUM if followed by numeric col ("total marks")
    if has_count:
        primary = "COUNT"
        add_op("COUNT")
    elif has_avg and "RANK_AVG_DESC" not in canonicals and "RANK_AVG_ASC" not in canonicals:
        primary = "AVG"
        add_op("AVG")
    elif has_sum and any(t.lower in {"marks", "credits", "score", "scores", "age", "revenue", "price", "salary", "amount"} for t in tokens):
        primary = "SUM"
        add_op("SUM")
    elif has_max and not has_rank_desc and "LIMIT_TOP" not in canonicals:
        # "Find maximum marks" -> MAX, vs "Show highest scoring students" -> RANK_DESC + SELECT
        if any(m.matched_text.lower() in {"maximum", "minimum", "max", "min", "maximum marks", "max marks", "highest value"} for m in matches):
            primary = "MAX"
            add_op("MAX")
        elif any(t.lower in {"students", "learners", "courses", "departments"} for t in tokens):
            has_rank_desc = True
            primary = "SELECT"
        else:
            primary = "MAX"
            add_op("MAX")
    elif has_min and not has_rank_asc:
        if any(m.matched_text.lower() in {"minimum", "min", "minimum marks", "min marks", "lowest value"} for m in matches):
            primary = "MIN"
            add_op("MIN")
        elif any(t.lower in {"students", "learners", "courses", "departments"} for t in tokens):
            has_rank_asc = True
            primary = "SELECT"
        else:
            primary = "MIN"
            add_op("MIN")

    if primary == "SELECT":
        add_op("SELECT")

    # 3. Modifiers
    is_distinct = "DISTINCT" in canonicals
    if is_distinct:
        add_op("DISTINCT")

    if "GROUP_BY" in canonicals:
        add_op("GROUP_BY")

    if "HAVING" in canonicals:
        add_op("HAVING")

    if "JOIN" in canonicals or "FILTER_JOIN" in canonicals:
        add_op("JOIN")

    if "LEFT_JOIN_NULL" in canonicals:
        add_op("LEFT_JOIN")
        add_op("NULL_CHECK")

    if any(c in canonicals for c in ("IS_NULL", "IS_NOT_NULL", "IS_NULL_OR_EXCLUDE")):
        add_op("NULL_CHECK")

    if any(c in canonicals for c in ("LIKE_PREFIX", "LIKE_SUFFIX", "LIKE_CONTAINS")):
        add_op("PATTERN_MATCH")

    if any(c in canonicals for c in ("DATE_AFTER", "DATE_BEFORE", "DATE_BETWEEN", "DATE_YEAR")):
        add_op("DATE_FILTER")
        add_op("FILTER")

    if any(c.startswith("OP_") or c in {"FILTER", "EXCLUDE", "NEGATE"} for c in canonicals):
        add_op("FILTER")

    # 4. Sorting & Ranking
    sort_dir: str | None = None
    if "ORDER_ASC" in canonicals or has_rank_asc:
        sort_dir = "ASC"
        add_op("SORT")
    if "ORDER_DESC" in canonicals or has_rank_desc or "RANK_AVG_DESC" in canonicals or "LIMIT_TOP" in canonicals:
        sort_dir = "DESC"
        add_op("SORT")
    if "RANK_AVG_DESC" in canonicals:
        add_op("AVG")
        sort_dir = "DESC"
    elif "RANK_AVG_ASC" in canonicals:
        add_op("AVG")
        sort_dir = "ASC"

    # 5. LIMIT extraction (e.g., "top 5", "first 10", "limit to 20", "show only 3")
    limit_val: int | None = None
    for m in matches:
        if m.canonical_operation in {"LIMIT_TOP", "LIMIT_FIRST", "LIMIT_LAST", "LIMIT"}:
            next_idx = m.end_token_idx + 1
            if next_idx < len(tokens) and tokens[next_idx].token_type == "number":
                try:
                    limit_val = int(float(tokens[next_idx].text))
                    add_op("LIMIT")
                    break
                except ValueError:
                    pass
            # Also check e.g. "5 records" / "10 rows"
            if next_idx + 1 < len(tokens) and tokens[next_idx].token_type == "word" and tokens[next_idx + 1].token_type == "number":
                try:
                    limit_val = int(float(tokens[next_idx + 1].text))
                    add_op("LIMIT")
                    break
                except ValueError:
                    pass

    if limit_val is None:
        # Pattern "<number> records/rows/students" near start
        for idx, tok in enumerate(tokens[:-1]):
            if tok.token_type == "number" and tokens[idx + 1].lower in {"records", "rows", "entries"}:
                if idx == 0 or tokens[idx - 1].lower in {"only", "first", "top", "last", "limit"}:
                    limit_val = int(float(tok.text))
                    add_op("LIMIT")
                    break

    # Confidence estimation for intent
    has_explicit_verb = any(m.category in {"Retrieval", "Counting", "Aggregation", "Ranking", "Sorting"} for m in matches)
    intent_conf = 0.95 if has_explicit_verb else (0.78 if matches else 0.35)

    return IntentClassification(
        primary_intent=primary,
        operations=ops,
        is_distinct=is_distinct,
        has_ranking=has_rank_desc or has_rank_asc or ("LIMIT_TOP" in canonicals),
        sort_direction=sort_dir,
        limit_value=limit_val,
        unsafe_detected=False,
        ambiguous_terms=ambiguous_terms,
        confidence=intent_conf,
    )
