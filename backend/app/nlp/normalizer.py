"""Text normalization module preserving numbers, dates, quoted values, and logical operators."""

from __future__ import annotations

import re
from dataclasses import dataclass

NUMBER_WORDS: dict[str, str] = {
    "zero": "0",
    "one": "1",
    "two": "2",
    "three": "3",
    "four": "4",
    "five": "5",
    "six": "6",
    "seven": "7",
    "eight": "8",
    "nine": "9",
    "ten": "10",
    "eleven": "11",
    "twelve": "12",
    "thirteen": "13",
    "fourteen": "14",
    "fifteen": "15",
    "sixteen": "16",
    "seventeen": "17",
    "eighteen": "18",
    "nineteen": "19",
    "twenty": "20",
    "thirty": "30",
    "forty": "40",
    "fifty": "50",
    "sixty": "60",
    "seventy": "70",
    "eighty": "80",
    "ninety": "90",
    "hundred": "100",
}

SPELLING_VARIANTS: dict[str, str] = {
    "learners": "students",
    "learner": "student",
    "pupils": "students",
    "pupil": "student",
    "enrolments": "enrollments",
    "enrolment": "enrollment",
    "enrolled": "enrolled",
    "analyse": "analyze",
    "summarise": "summarize",
    "centres": "centers",
    "centre": "center",
    "programme": "program",
    "programmes": "programs",
    "dept": "department",
    "depts": "departments",
    "avg": "average",
    "max": "maximum",
    "min": "minimum",
    "asc": "ascending",
    "desc": "descending",
    "retrive": "retrieve",
    "retreive": "retrieve",
    "studnts": "students",
    "studnt": "student",
    "stdents": "students",
    "deparment": "department",
    "departmnt": "department",
    "attendence": "attendance",
    "atendance": "attendance",
    "courss": "courses",
    "cources": "courses",
    "alphabeticaly": "alphabetically",
    "alfabetically": "alphabetically",
    "emial": "email",
    "e-mail": "email",
}

PRESERVED_LOGICAL_WORDS = {
    "not",
    "without",
    "never",
    "no",
    "only",
    "except",
    "excluding",
    "before",
    "after",
    "between",
    "and",
    "or",
    "above",
    "below",
    "under",
    "over",
    "each",
    "per",
    "every",
    "all",
    "unique",
    "distinct",
    "null",
    "missing",
    "empty",
}

MONTH_MAP = {
    "january": "01", "jan": "01",
    "february": "02", "feb": "02",
    "march": "03", "mar": "03",
    "april": "04", "apr": "04",
    "may": "05",
    "june": "06", "jun": "06",
    "july": "07", "jul": "07",
    "august": "08", "aug": "08",
    "september": "09", "sep": "09", "sept": "09",
    "october": "10", "oct": "10",
    "november": "11", "nov": "11",
    "december": "12", "dec": "12",
}


@dataclass
class NormalizedText:
    original: str
    normalized: str
    quoted_literals: list[str]
    dates_found: list[str]
    spelling_corrections: dict[str, str]


def normalize_text(text: str) -> NormalizedText:
    """Normalize input sentence while preserving quoted literals, dates, numbers, and negations."""
    original = text or ""
    working = original.strip()

    # Unify smart quotes
    working = working.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")

    # Extract quoted literals with placeholders so their casing & punctuation stay intact
    quoted_literals: list[str] = []

    def _replace_quote(match: re.Match[str]) -> str:
        val = match.group(1)
        idx = len(quoted_literals)
        quoted_literals.append(val)
        return f" __QUOTED_{idx}__ "

    working = re.sub(r'"([^"]+)"|\'([^\']+)\'', lambda m: _replace_quote_group(m, quoted_literals), working)

    # Convert natural dates like "January 15, 2023" or "15 Jan 2023" to ISO YYYY-MM-DD
    dates_found: list[str] = []

    def _month_day_year(m: re.Match[str]) -> str:
        mon = MONTH_MAP.get(m.group(1).lower())
        day = int(m.group(2))
        year = m.group(3)
        if mon and 1 <= day <= 31:
            iso = f"{year}-{mon}-{day:02d}"
            dates_found.append(iso)
            return iso
        return m.group(0)

    def _day_month_year(m: re.Match[str]) -> str:
        day = int(m.group(1))
        mon = MONTH_MAP.get(m.group(2).lower())
        year = m.group(3)
        if mon and 1 <= day <= 31:
            iso = f"{year}-{mon}-{day:02d}"
            dates_found.append(iso)
            return iso
        return m.group(0)

    working = re.sub(
        r"\b(" + "|".join(MONTH_MAP.keys()) + r")\s+(\d{1,2}),?\s+(\d{4})\b",
        _month_day_year,
        working,
        flags=re.IGNORECASE,
    )
    working = re.sub(
        r"\b(\d{1,2})\s+(" + "|".join(MONTH_MAP.keys()) + r")\s+(\d{4})\b",
        _day_month_year,
        working,
        flags=re.IGNORECASE,
    )

    for iso_match in re.findall(r"\b\d{4}-\d{2}-\d{2}\b", working):
        if iso_match not in dates_found:
            dates_found.append(iso_match)

    # Normalize operators separated from tokens cleanly (>=, <=, !=, =, >, <)
    working = re.sub(r"(<=|>=|!=|<>|=|<|>)", r" \1 ", working)

    # Remove trailing sentence punctuation while preserving internal hyphens/dots/underscores
    working = re.sub(r"[?!;]+", " ", working)
    working = re.sub(r"(?<!\d)[.,](?!\d)", " ", working)

    # Normalize whitespace and apply spelling variants (case-insensitive, preserving capitalized proper nouns in tokens later)
    raw_words = working.split()
    normalized_words: list[str] = []
    spelling_corrections: dict[str, str] = {}

    for w in raw_words:
        if w.startswith("__QUOTED_"):
            normalized_words.append(w)
            continue
        low = w.lower()
        # Handle hyphenated suffixes like department-wise -> department wise
        if low.endswith("-wise"):
            base = low[:-5]
            normalized_words.extend([base, "wise"])
            continue
        if low in SPELLING_VARIANTS and low != SPELLING_VARIANTS[low]:
            corrected = SPELLING_VARIANTS[low]
            spelling_corrections[w] = corrected
            normalized_words.append(corrected)
        elif low in NUMBER_WORDS and low != "one":
            # Convert number words like "five", "ten", "twenty" cleanly
            normalized_words.append(NUMBER_WORDS[low])
        else:
            normalized_words.append(w)

    # Re-inject quoted placeholders with quotes so tokenizer sees them as quoted tokens
    rebuilt = " ".join(normalized_words)
    for idx, val in enumerate(quoted_literals):
        rebuilt = rebuilt.replace(f"__QUOTED_{idx}__", f'"{val}"')
    rebuilt = re.sub(r"\s+", " ", rebuilt).strip()

    return NormalizedText(
        original=original,
        normalized=rebuilt,
        quoted_literals=quoted_literals,
        dates_found=dates_found,
        spelling_corrections=spelling_corrections,
    )


def _replace_quote_group(match: re.Match[str], quoted_literals: list[str]) -> str:
    val = match.group(1) if match.group(1) is not None else match.group(2)
    idx = len(quoted_literals)
    quoted_literals.append(val)
    return f" __QUOTED_{idx}__ "
