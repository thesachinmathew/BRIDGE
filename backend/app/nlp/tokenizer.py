"""Deterministic tokenizer and morphological lemmatizer for BRIDGE."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

from app.nlp.normalizer import NormalizedText, normalize_text

IRREGULAR_LEMMAS: dict[str, str] = {
    "cities": "city",
    "entries": "entry",
    "queries": "query",
    "categories": "category",
    "faculties": "faculty",
    "classes": "class",
    "courses": "course",
    "statuses": "status",
    "marks": "marks",
    "scoring": "score",
    "scored": "score",
    "scores": "score",
    "enrolled": "enroll",
    "enrollments": "enrollment",
    "admitted": "admit",
    "starting": "start",
    "starts": "start",
    "started": "start",
    "ending": "end",
    "ends": "end",
    "ended": "end",
    "containing": "contain",
    "contains": "contain",
    "including": "include",
    "excluding": "exclude",
    "highest": "highest",
    "lowest": "lowest",
    "younger": "younger",
    "older": "older",
    "greater": "greater",
    "less": "less",
    "fewer": "fewer",
    "children": "child",
    "people": "person",
}


@dataclass
class Token:
    index: int
    text: str
    lower: str
    lemma: str
    token_type: str  # word | number | date | quoted | operator
    start: int
    end: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "index": self.index,
            "text": self.text,
            "lower": self.lower,
            "lemma": self.lemma,
            "token_type": self.token_type,
            "start": self.start,
            "end": self.end,
        }


def lemmatize_word(word: str) -> str:
    low = word.lower()
    if low in IRREGULAR_LEMMAS:
        return IRREGULAR_LEMMAS[low]
    if len(low) > 4 and low.endswith("ies"):
        return low[:-3] + "y"
    if len(low) > 4 and low.endswith("ses"):
        return low[:-2]
    if len(low) > 3 and low.endswith("s") and not low.endswith(("ss", "us", "is")):
        return low[:-1]
    return low


TOKEN_PATTERN = re.compile(
    r'"[^"]+"|\d{4}-\d{2}-\d{2}|<=|>=|!=|<>|[=<>]|\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*'
)


def tokenize(text_or_norm: str | NormalizedText) -> list[Token]:
    """Tokenize normalized text into typed tokens with offsets and lemmas."""
    norm = text_or_norm if isinstance(text_or_norm, NormalizedText) else normalize_text(text_or_norm)
    tokens: list[Token] = []
    for idx, match in enumerate(TOKEN_PATTERN.finditer(norm.normalized)):
        raw = match.group(0)
        if raw.startswith('"') and raw.endswith('"'):
            inner = raw[1:-1]
            tokens.append(
                Token(
                    index=idx,
                    text=inner,
                    lower=inner.lower(),
                    lemma=inner.lower(),
                    token_type="quoted",
                    start=match.start(),
                    end=match.end(),
                )
            )
        elif re.fullmatch(r"\d{4}-\d{2}-\d{2}", raw):
            tokens.append(
                Token(
                    index=idx,
                    text=raw,
                    lower=raw,
                    lemma=raw,
                    token_type="date",
                    start=match.start(),
                    end=match.end(),
                )
            )
        elif raw in {"<=", ">=", "!=", "<>", "=", "<", ">"}:
            tokens.append(
                Token(
                    index=idx,
                    text=raw,
                    lower=raw,
                    lemma=raw,
                    token_type="operator",
                    start=match.start(),
                    end=match.end(),
                )
            )
        elif re.fullmatch(r"\d+(?:\.\d+)?", raw):
            tokens.append(
                Token(
                    index=idx,
                    text=raw,
                    lower=raw,
                    lemma=raw,
                    token_type="number",
                    start=match.start(),
                    end=match.end(),
                )
            )
        else:
            tokens.append(
                Token(
                    index=idx,
                    text=raw,
                    lower=raw.lower(),
                    lemma=lemmatize_word(raw),
                    token_type="word",
                    start=match.start(),
                    end=match.end(),
                )
            )
    return tokens
