"""Priority-ordered multiword phrase and vocabulary matcher."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from app.nlp.synonyms import SynonymResolver, best_fuzzy_match
from app.nlp.tokenizer import Token

STOP_FILLER_WORDS = {"the", "a", "an", "of", "to", "for", "me", "please", "can", "you", "give", "tell", "are", "be", "do", "does"}


@dataclass
class MatchedVocabularyItem:
    matched_text: str
    canonical_operation: str
    category: str
    target_mapping: str
    match_type: str  # phrase | exact | synonym | fuzzy
    priority: int
    start_token_idx: int
    end_token_idx: int
    confidence: float
    entry_id: int | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "matched_text": self.matched_text,
            "canonical_operation": self.canonical_operation,
            "category": self.category,
            "target_mapping": self.target_mapping,
            "match_type": self.match_type,
            "priority": self.priority,
            "start_token_idx": self.start_token_idx,
            "end_token_idx": self.end_token_idx,
            "confidence": round(self.confidence, 3),
            "entry_id": self.entry_id,
        }


@dataclass
class PhraseMatchResult:
    matches: list[MatchedVocabularyItem]
    matched_token_indices: set[int]
    unrecognized_tokens: list[Token]


def match_vocabulary(
    tokens: list[Token],
    resolver: SynonymResolver,
    fuzzy_threshold: float = 84.0,
) -> PhraseMatchResult:
    """Match multiword phrases first (longest & highest priority), then single tokens & fuzzy variants."""
    matches: list[MatchedVocabularyItem] = []
    consumed: set[int] = set()
    n = len(tokens)

    # Pass 1: Multiword phrase patterns (already sorted longest + highest priority first)
    for phrase_words, entry in resolver.phrase_entries:
        plen = len(phrase_words)
        if plen > n:
            continue
        for i in range(0, n - plen + 1):
            if any(idx in consumed for idx in range(i, i + plen)):
                continue
            window = tokens[i : i + plen]
            if any(t.token_type in {"quoted", "number", "date", "operator"} for t in window):
                continue
            # Match either raw lower words or lemmatized words
            low_match = all(window[k].lower == phrase_words[k] for k in range(plen))
            lemma_match = all(
                window[k].lemma == phrase_words[k] or window[k].lower == phrase_words[k]
                for k in range(plen)
            )
            if low_match or lemma_match:
                matches.append(
                    MatchedVocabularyItem(
                        matched_text=" ".join(t.text for t in window),
                        canonical_operation=entry["canonical_operation"],
                        category=entry["category"],
                        target_mapping=entry.get("target_mapping", entry["canonical_operation"]),
                        match_type="phrase",
                        priority=entry.get("priority", 70),
                        start_token_idx=i,
                        end_token_idx=i + plen - 1,
                        confidence=1.0 if low_match else 0.96,
                        entry_id=entry.get("id"),
                    )
                )
                for idx in range(i, i + plen):
                    consumed.add(idx)

    # Pass 2: Single tokens (exact -> lemma -> synonym -> fuzzy)
    for i, tok in enumerate(tokens):
        if i in consumed:
            continue
        if tok.token_type != "word":
            continue

        hit = resolver.lookup_exact_or_synonym(tok.lower)
        if hit is None and tok.lemma != tok.lower:
            hit = resolver.lookup_exact_or_synonym(tok.lemma)

        if hit is not None:
            entry, mtype = hit
            matches.append(
                MatchedVocabularyItem(
                    matched_text=tok.text,
                    canonical_operation=entry["canonical_operation"],
                    category=entry["category"],
                    target_mapping=entry.get("target_mapping", entry["canonical_operation"]),
                    match_type=mtype,
                    priority=entry.get("priority", 50),
                    start_token_idx=i,
                    end_token_idx=i,
                    confidence=1.0 if mtype == "exact" else 0.92,
                    entry_id=entry.get("id"),
                )
            )
            consumed.add(i)
            continue

        # Fuzzy fallback for spelling variations on meaningful content words
        if tok.lower not in STOP_FILLER_WORDS and len(tok.lower) >= 5:
            fmatch = best_fuzzy_match(tok.lower, resolver.single_terms, threshold=fuzzy_threshold)
            if fmatch:
                entry = resolver.exact_map[fmatch.candidate]
                matches.append(
                    MatchedVocabularyItem(
                        matched_text=tok.text,
                        canonical_operation=entry["canonical_operation"],
                        category=entry["category"],
                        target_mapping=entry.get("target_mapping", entry["canonical_operation"]),
                        match_type="fuzzy",
                        priority=entry.get("priority", 50),
                        start_token_idx=i,
                        end_token_idx=i,
                        confidence=round(fmatch.score / 100.0, 3),
                        entry_id=entry.get("id"),
                    )
                )
                consumed.add(i)

    matches.sort(key=lambda m: m.start_token_idx)

    unrecognized: list[Token] = []
    for i, tok in enumerate(tokens):
        if i in consumed:
            continue
        if tok.token_type == "word" and tok.lower not in STOP_FILLER_WORDS:
            unrecognized.append(tok)

    return PhraseMatchResult(
        matches=matches,
        matched_token_indices=consumed,
        unrecognized_tokens=unrecognized,
    )
