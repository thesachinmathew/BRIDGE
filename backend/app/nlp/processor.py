"""End-to-end local NLP processing orchestrator with per-stage timing."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from app.core.config import CONFIDENCE_THRESHOLD, DEFAULT_RESULT_LIMIT
from app.database.manager import DatabaseSchema
from app.nlp.condition_parser import parse_conditions
from app.nlp.confidence import ConfidenceAssessment, evaluate_confidence
from app.nlp.entity_extractor import extract_entities
from app.nlp.intent_classifier import classify_intent
from app.nlp.normalizer import normalize_text
from app.nlp.phrase_matcher import match_vocabulary
from app.nlp.query_builder import build_sql_query
from app.nlp.schema_linker import link_schema
from app.nlp.synonyms import SynonymResolver
from app.nlp.tokenizer import tokenize
from app.nlp.vocabulary import VocabularyRepository


@dataclass
class NLPPipelineResult:
    original_input: str
    normalized_text: str
    spelling_corrections: dict[str, str]
    tokens: list[dict[str, Any]]
    matched_vocabulary: list[dict[str, Any]]
    unrecognized_terms: list[str]
    intent: dict[str, Any]
    entities: dict[str, Any]
    schema_links: dict[str, Any]
    conditions: list[dict[str, Any]]
    structured_query: dict[str, Any] | None
    generated_sql: str
    parameterized_sql: str
    params: list[Any]
    explanation: str
    confidence: ConfidenceAssessment
    timings: dict[str, float]
    status: str  # ready | clarification_required | rejected

    def to_dict(self) -> dict[str, Any]:
        return {
            "original_input": self.original_input,
            "normalized_text": self.normalized_text,
            "spelling_corrections": self.spelling_corrections,
            "tokens": self.tokens,
            "matched_vocabulary": self.matched_vocabulary,
            "unrecognized_terms": self.unrecognized_terms,
            "intent": self.intent,
            "entities": self.entities,
            "schema_links": self.schema_links,
            "conditions": self.conditions,
            "structured_query": self.structured_query,
            "generated_sql": self.generated_sql,
            "parameterized_sql": self.parameterized_sql,
            "params": self.params,
            "explanation": self.explanation,
            "confidence": self.confidence.to_dict(),
            "timings": self.timings,
            "status": self.status,
        }


class NLPProcessor:
    """Coordinates all deterministic NLP stages and refreshes seamlessly on vocabulary updates."""

    def __init__(self, vocab_repo: VocabularyRepository) -> None:
        self.vocab_repo = vocab_repo
        self.resolver = SynonymResolver(self.vocab_repo.list_entries())

    def reload_vocabulary(self) -> int:
        entries = self.vocab_repo.list_entries()
        self.resolver = SynonymResolver(entries)
        return len(entries)

    def process(
        self,
        text: str,
        schema: DatabaseSchema,
        fuzzy_threshold: float = 84.0,
        confidence_threshold: float = CONFIDENCE_THRESHOLD,
        default_limit: int = DEFAULT_RESULT_LIMIT,
    ) -> NLPPipelineResult:
        t_start = time.perf_counter()

        # Stage 1: Normalization
        t0 = time.perf_counter()
        norm = normalize_text(text)
        t_norm = (time.perf_counter() - t0) * 1000.0

        # Stage 2: Tokenization
        t0 = time.perf_counter()
        tokens = tokenize(norm)
        t_tok = (time.perf_counter() - t0) * 1000.0

        # Stage 3: Vocabulary & Phrase Matching
        t0 = time.perf_counter()
        phrase_res = match_vocabulary(tokens, self.resolver, fuzzy_threshold=fuzzy_threshold)
        t_vocab = (time.perf_counter() - t0) * 1000.0

        # Stage 4: Intent Classification
        t0 = time.perf_counter()
        intent = classify_intent(tokens, phrase_res.matches)
        t_intent = (time.perf_counter() - t0) * 1000.0

        # Stage 5: Entity Extraction & Schema Linking (skip on unsafe requests)
        t0 = time.perf_counter()
        if intent.unsafe_detected:
            from app.nlp.entity_extractor import EntityExtractionResult
            from app.nlp.schema_linker import SchemaLinkResult
            entities = EntityExtractionResult()
            links = SchemaLinkResult(
                primary_table=None,
                required_tables=[],
                joins=[],
                selected_columns=[],
                group_by_columns=[],
                order_by=[],
            )
            conditions = []
        else:
            entities = extract_entities(tokens, phrase_res.matches, schema, fuzzy_threshold=fuzzy_threshold)
            links = link_schema(tokens, phrase_res.matches, entities, intent, schema)
            conditions = parse_conditions(tokens, phrase_res.matches, entities, intent, links, schema)
        t_link = (time.perf_counter() - t0) * 1000.0

        # Stage 6: Confidence Evaluation & SQL Construction
        t0 = time.perf_counter()
        confidence = evaluate_confidence(
            tokens, phrase_res, intent, entities, links, conditions, schema, threshold=confidence_threshold
        )

        if confidence.rejection_reason:
            status = "rejected"
            built_ir = None
            sql = ""
            param_sql = ""
            params: list[Any] = []
            explanation = confidence.rejection_reason
        elif confidence.requires_clarification or not links.primary_table:
            status = "clarification_required"
            built_ir = None
            sql = ""
            param_sql = ""
            params = []
            explanation = confidence.clarification_prompt or "Clarification required before generating SQL."
        else:
            built = build_sql_query(intent, links, conditions, schema, default_limit=default_limit)
            status = "ready"
            built_ir = built.structured_query.to_dict()
            sql = built.sql
            param_sql = built.parameterized_sql
            params = built.params
            explanation = built.explanation
        t_gen = (time.perf_counter() - t0) * 1000.0

        total_ms = (time.perf_counter() - t_start) * 1000.0

        return NLPPipelineResult(
            original_input=text,
            normalized_text=norm.normalized,
            spelling_corrections=norm.spelling_corrections,
            tokens=[t.to_dict() for t in tokens],
            matched_vocabulary=[m.to_dict() for m in phrase_res.matches],
            unrecognized_terms=confidence.ambiguous_terms,
            intent=intent.to_dict(),
            entities={
                "tables": [e.to_dict() for e in entities.table_mentions],
                "columns": [e.to_dict() for e in entities.column_mentions],
                "values": [e.to_dict() for e in entities.value_mentions],
            },
            schema_links=links.to_dict(),
            conditions=[c.to_dict() for c in conditions],
            structured_query=built_ir,
            generated_sql=sql,
            parameterized_sql=param_sql,
            params=params,
            explanation=explanation,
            confidence=confidence,
            timings={
                "preprocessing_ms": round(t_norm + t_tok, 3),
                "normalization_ms": round(t_norm, 3),
                "tokenization_ms": round(t_tok, 3),
                "vocabulary_matching_ms": round(t_vocab, 3),
                "intent_extraction_ms": round(t_intent, 3),
                "schema_linking_ms": round(t_link, 3),
                "sql_generation_ms": round(t_gen, 3),
                "total_nlp_ms": round(total_ms, 3),
            },
            status=status,
        )
