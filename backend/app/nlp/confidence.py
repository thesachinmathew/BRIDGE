"""Transparent multi-factor confidence scoring and clarification system."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from app.core.config import CONFIDENCE_THRESHOLD
from app.database.manager import DatabaseSchema
from app.nlp.condition_parser import QueryCondition
from app.nlp.entity_extractor import EntityExtractionResult
from app.nlp.intent_classifier import IntentClassification
from app.nlp.phrase_matcher import PhraseMatchResult
from app.nlp.schema_linker import SchemaLinkResult
from app.nlp.tokenizer import Token


@dataclass
class ConfidenceAssessment:
    overall_score: float
    components: dict[str, float]
    requires_clarification: bool
    clarification_prompt: str | None = None
    ambiguous_terms: list[str] = field(default_factory=list)
    candidate_mappings: list[dict[str, str]] = field(default_factory=list)
    rejection_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "overall_score": round(self.overall_score, 3),
            "components": {k: round(v, 3) for k, v in self.components.items()},
            "requires_clarification": self.requires_clarification,
            "clarification_prompt": self.clarification_prompt,
            "ambiguous_terms": self.ambiguous_terms,
            "candidate_mappings": self.candidate_mappings,
            "rejection_reason": self.rejection_reason,
        }


def evaluate_confidence(
    tokens: list[Token],
    phrase_res: PhraseMatchResult,
    intent: IntentClassification,
    entities: EntityExtractionResult,
    links: SchemaLinkResult,
    conditions: list[QueryCondition],
    schema: DatabaseSchema,
    threshold: float = CONFIDENCE_THRESHOLD,
) -> ConfidenceAssessment:
    """Calculate transparent factor-based confidence and detect ambiguity or unsupported queries."""
    if intent.unsafe_detected:
        return ConfidenceAssessment(
            overall_score=0.0,
            components={
                "intent_recognition": 1.0,
                "entity_matching": 0.0,
                "schema_mapping": 0.0,
                "condition_extraction": 0.0,
                "relationship_resolution": 0.0,
                "query_completeness": 0.0,
            },
            requires_clarification=False,
            rejection_reason=(
                f"Read-only security policy: write or DDL operation ({', '.join(intent.unsafe_terms)}) is prohibited."
            ),
        )

    # Check ambiguous terms like "recent" without an explicit date/limit
    if intent.ambiguous_terms and not any(c.operator in {">", "<", "BETWEEN"} for c in conditions):
        term = intent.ambiguous_terms[0]
        return ConfidenceAssessment(
            overall_score=0.38,
            components={
                "intent_recognition": intent.confidence,
                "entity_matching": 0.8 if links.primary_table else 0.2,
                "schema_mapping": links.confidence,
                "condition_extraction": 0.15,
                "relationship_resolution": 1.0 if not links.ambiguities else 0.4,
                "query_completeness": 0.3,
            },
            requires_clarification=True,
            clarification_prompt=(
                f"The term '{term}' is ambiguous because no time window is defined. "
                "What time period or date cutoff should be considered recent (for example: admitted after 2024-01-01, or top 10 newest first)?"
            ),
            ambiguous_terms=intent.ambiguous_terms,
            candidate_mappings=[
                {"label": "Admitted after 2024-01-01", "suggested_query": f"Find {links.primary_table or 'students'} admitted after 2024-01-01"},
                {"label": "Latest 10 records", "suggested_query": f"Show top 10 {links.primary_table or 'students'} sorted by admission_date descending"},
            ],
        )

    # Component 1: Intent recognition
    intent_score = intent.confidence

    # Component 2: Entity matching (did we find a real table/column in active schema?)
    has_table = links.primary_table is not None
    entity_score = 0.0
    if has_table:
        all_ents = entities.table_mentions + entities.column_mentions + entities.value_mentions
        entity_score = sum(e.score for e in all_ents) / len(all_ents) if all_ents else 0.75

    # Component 3: Schema mapping & unrecognized token penalty
    unrec_count = len(phrase_res.unrecognized_tokens)
    total_words = max(1, sum(1 for t in tokens if t.token_type == "word"))
    # Subtract tokens that were recognized as entities or categorical values!
    entity_tok_indices = set()
    for e in entities.table_mentions + entities.column_mentions + entities.value_mentions:
        for k in range(e.token_index, e.end_token_index + 1):
            entity_tok_indices.add(k)
    truly_unknown = [t for t in phrase_res.unrecognized_tokens if t.index not in entity_tok_indices]
    unknown_ratio = len(truly_unknown) / total_words
    schema_score = max(0.0, links.confidence - (unknown_ratio * 0.45))

    # Component 4: Condition extraction
    needs_condition = any(
        m.category in {"Comparison", "Filtering", "Exclusion", "Pattern matching", "Date expressions"}
        for m in phrase_res.matches
    )
    if needs_condition:
        cond_score = 0.95 if conditions else 0.25
    else:
        cond_score = 0.9

    # Component 5: Relationship resolution
    rel_score = 1.0 if not links.ambiguities else 0.35

    # Component 6: Query completeness
    completeness = 1.0 if (has_table and not links.ambiguities and (not needs_condition or conditions)) else 0.45

    components = {
        "intent_recognition": intent_score,
        "entity_matching": entity_score,
        "schema_mapping": schema_score,
        "condition_extraction": cond_score,
        "relationship_resolution": rel_score,
        "query_completeness": completeness,
    }

    overall = (
        0.20 * intent_score
        + 0.22 * entity_score
        + 0.22 * schema_score
        + 0.14 * cond_score
        + 0.12 * rel_score
        + 0.10 * completeness
    )

    # Trigger clarification if no target entity could be mapped or majority of words are unrecognized
    if not has_table or unknown_ratio >= 0.65:
        avail = list(schema.tables.keys())
        return ConfidenceAssessment(
            overall_score=min(overall, 0.3),
            components=components,
            requires_clarification=True,
            clarification_prompt=(
                "No table or column in the active database matched your request. "
                f"Available tables in '{schema.database_name}': {', '.join(avail)}."
            ),
            ambiguous_terms=[t.text for t in truly_unknown],
            candidate_mappings=[
                {"label": f"Query {t}", "suggested_query": f"Retrieve {t} data"} for t in avail[:5]
            ],
        )

    if links.ambiguities or overall < threshold:
        cand_maps = [
            {"label": f"Retrieve {t}", "suggested_query": f"Retrieve {t} data"}
            for t in list(schema.tables.keys())[:4]
        ]
        msg = (
            links.ambiguities[0]["message"]
            if links.ambiguities
            else (
                f"Interpretation confidence ({overall:.0%}) is below the threshold ({threshold:.0%}). "
                + (
                    f"Unrecognized terms: {', '.join(t.text for t in truly_unknown)}."
                    if truly_unknown
                    else "Please refine the target entity or filter condition."
                )
            )
        )
        return ConfidenceAssessment(
            overall_score=overall,
            components=components,
            requires_clarification=True,
            clarification_prompt=msg,
            ambiguous_terms=[t.text for t in truly_unknown],
            candidate_mappings=cand_maps,
        )

    return ConfidenceAssessment(
        overall_score=overall,
        components=components,
        requires_clarification=False,
        ambiguous_terms=[t.text for t in truly_unknown],
    )
