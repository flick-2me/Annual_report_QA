"""Checks that keep answers grounded in the reports.

Gate 0 (scope):     refuse investment advice / share-price prediction.
Gate 1 (evidence):  refuse if retrieval found too little of the question's terms.
Gate 2 (grounding): every citation must be a retrieved chunk, and every number
                    in the answer must appear in the cited text.
"""
import re

from src.retrieve import content_terms, idf, tokenize

OUT_OF_SCOPE_PATTERNS = [
    r"\bshould i (buy|sell|invest|hold)\b",
    r"\b(buy|sell|hold) (the )?(stock|share|shares)\b",
    r"\b(share|stock) price (prediction|forecast|target)\b",
    r"\bpredict(ion)? .*(share|stock) price\b",
    r"\btarget price\b",
    r"\binvestment advice\b",
    r"\bwhich (stock|share|company) (should|to) (i )?(buy|invest)\b",
    r"\bgood investment\b",
]

# Share of the question's meaning (rarity-weighted words) that must appear
# together in one retrieved chunk. Rare words such as "Infosys" or "Antarctica"
# weigh most, so a question about something the reports never mention fails.
MIN_TERM_COVERAGE = 0.6


def is_out_of_scope(question: str) -> bool:
    q = question.lower()
    return any(re.search(p, q) for p in OUT_OF_SCOPE_PATTERNS)


def term_coverage(question: str, chunks: list[dict], top_n: int = 5) -> float:
    """Best rarity-weighted share of the question's terms found in a single chunk."""
    terms = set(content_terms(question))
    if not terms:
        return 0.0
    weights = {t: idf(t) for t in terms}
    total = sum(weights.values())
    best = 0.0
    for c in chunks[:top_n]:
        present = terms & set(tokenize(c["text"]))
        best = max(best, sum(weights[t] for t in present) / total)
    return best


def has_enough_evidence(question: str, chunks: list[dict]) -> bool:
    return bool(chunks) and term_coverage(question, chunks) >= MIN_TERM_COVERAGE


_NUMBER = re.compile(r"\d[\d,]*(?:\.\d+)?")


def numbers_in(text: str) -> set[str]:
    """Numbers with commas removed, ignoring 1-digit values and fiscal-year labels."""
    found = set()
    for m in _NUMBER.findall(text):
        n = m.replace(",", "").rstrip(".")
        if len(n.replace(".", "")) < 2:
            continue
        found.add(n)
    return found


_YEAR_LABELS = re.compile(
    r"\b(?:FY\s?)?20\d\d\s?[-–/]\s?\d{2,4}\b"   # 2025-26, FY2025-26
    r"|\bFY\s?'?\d{2,4}\b"                      # FY26, FY 2026
    r"|\b(?:19|20)\d\d\b",                         # 2026
    re.IGNORECASE,
)


def unsupported_numbers(answer: str, cited_texts: list[str]) -> set[str]:
    """Numbers in the answer that appear in none of the cited chunks.

    Fiscal-year labels (FY26, 2025-26, 2026) are removed first: they name the
    period, they are not figures taken from the report.
    """
    source_numbers = numbers_in(" ".join(cited_texts))
    return numbers_in(_YEAR_LABELS.sub(" ", answer)) - source_numbers


def valid_citations(cited_ids: list[str], retrieved: list[dict]) -> list[dict]:
    """Keep only citations that point at chunks we actually retrieved."""
    by_id = {c["id"]: c for c in retrieved}
    seen, out = set(), []
    for cid in cited_ids:
        if cid in by_id and cid not in seen:
            seen.add(cid)
            out.append(by_id[cid])
    return out
