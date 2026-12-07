"""Local synonym resolution and RapidFuzz fuzzy matching for BRIDGE."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

try:
    from rapidfuzz import fuzz, process
    HAS_RAPIDFUZZ = True
except ImportError:  # pragma: no cover
    from difflib import SequenceMatcher
    HAS_RAPIDFUZZ = False


@dataclass
class FuzzyMatch:
    candidate: str
    score: float
    method: str


def similarity_score(a: str, b: str) -> float:
    """Return 0-100 similarity score between two strings."""
    if a == b:
        return 100.0
    if HAS_RAPIDFUZZ:
        return float(fuzz.ratio(a, b))
    return float(SequenceMatcher(None, a, b).ratio() * 100.0)


def best_fuzzy_match(
    query: str,
    candidates: list[str],
    threshold: float = 82.0,
) -> FuzzyMatch | None:
    """Find best local fuzzy match above threshold."""
    if not query or not candidates or len(query) < 5:
        return None
    q = query.lower()
    if HAS_RAPIDFUZZ:
        res = process.extractOne(q, candidates, scorer=fuzz.ratio)
        if res and res[1] >= threshold:
            return FuzzyMatch(candidate=res[0], score=float(res[1]), method="rapidfuzz")
        return None

    best_cand = None
    best_score = 0.0
    for c in candidates:
        s = similarity_score(q, c.lower())
        if s > best_score:
            best_score = s
            best_cand = c
    if best_cand and best_score >= threshold:
        return FuzzyMatch(candidate=best_cand, score=best_score, method="difflib")
    return None


class SynonymResolver:
    """In-memory index built from VocabularyRepository for fast deterministic & synonym lookup."""

    def __init__(self, entries: list[dict[str, Any]]) -> None:
        self.entries = entries
        self.exact_map: dict[str, dict[str, Any]] = {}
        self.synonym_map: dict[str, dict[str, Any]] = {}
        self.phrase_entries: list[tuple[list[str], dict[str, Any]]] = []
        self.single_terms: list[str] = []
        self._build_index()

    def _build_index(self) -> None:
        # Sort by priority desc, phrase token count desc
        sorted_entries = sorted(
            self.entries,
            key=lambda e: (len(e["term"].split()), e.get("priority", 50)),
            reverse=True,
        )
        for entry in sorted_entries:
            term = entry["term"].lower().strip()
            self.exact_map[term] = entry
            if " " in term:
                self.phrase_entries.append((term.split(), entry))
            else:
                self.single_terms.append(term)

            for pat in entry.get("phrase_patterns", []):
                p = str(pat).lower().strip()
                if p and p not in self.exact_map:
                    self.exact_map[p] = entry
                    if " " in p:
                        self.phrase_entries.append((p.split(), entry))

            for syn in entry.get("synonyms", []):
                s = str(syn).lower().strip()
                if not s:
                    continue
                if s not in self.synonym_map:
                    self.synonym_map[s] = entry
                if " " in s and s not in self.exact_map:
                    self.phrase_entries.append((s.split(), entry))

        # Ensure longest phrases are checked first
        self.phrase_entries.sort(key=lambda pair: (len(pair[0]), pair[1].get("priority", 50)), reverse=True)
        self.single_terms = sorted(set(self.single_terms))

    def lookup_exact_or_synonym(self, term_or_lemma: str) -> tuple[dict[str, Any], str] | None:
        key = term_or_lemma.lower().strip()
        if key in self.exact_map:
            return self.exact_map[key], "exact"
        if key in self.synonym_map:
            return self.synonym_map[key], "synonym"
        return None
