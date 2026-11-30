"""BM25 search over the report chunks.

    retrieve(query, company=None, k=8) -> list of chunk dicts, each with "score"

If the question names one or more companies, only those reports are searched.
If it names none (or several), results are balanced across companies so that a
comparison question gets evidence from every report it needs.
"""
import json
import re
from functools import lru_cache

from rank_bm25 import BM25Okapi

from src.config import CHUNKS_PATH, REPORTS

STOPWORDS = set("""
a an the and or of to in on for by with at from as is are was were be been being
what which who whom whose how why when where does do did has have had its it this
that these those than then their there they them our we you your i me my can could
should would will shall may might much many any some all each per vs versus between
compare comparison report reports annual give tell show list please about during year
""".split())


# Every report covers FY2025-26, so year words don't help find a page.
YEAR_WORDS = {"fy", "24", "25", "26", "2024", "2025", "2026"}


def stem(word: str) -> str:
    """Crude suffix stripping so "filed"/"files"/"file" and "revenues"/"revenue" match."""
    for suffix in ("ing", "ed", "es", "s", "e"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)]
    return word


def tokenize(text: str) -> list[str]:
    text = text.lower().replace(",", "").replace("’s", " ").replace("'s", " ")
    return [stem(t) for t in re.findall(r"[a-z]+|\d+(?:\.\d+)?", text) if len(t) > 1]


def content_terms(query: str) -> list[str]:
    """Query words that carry meaning (no stopwords, no company names)."""
    alias_words = {w for r in REPORTS for a in r["aliases"] for w in a.split()}
    stop = {stem(w) for w in STOPWORDS} | {stem(w) for w in alias_words} | YEAR_WORDS
    return [t for t in tokenize(query) if t not in stop]


def companies_in(query: str) -> list[str]:
    q = " " + re.sub(r"[^a-z ]", " ", query.lower()) + " "
    found = []
    for r in REPORTS:
        if any(f" {alias} " in q for alias in r["aliases"]):
            found.append(r["company"])
    return found


class Index:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["text"]) for c in chunks])
        self.max_idf = max(self.bm25.idf.values()) + 1.0
        self.by_company: dict[str, list[int]] = {}
        for i, c in enumerate(chunks):
            self.by_company.setdefault(c["company"], []).append(i)

    def search(self, query: str, companies: list[str], k: int) -> list[dict]:
        terms = content_terms(query) or tokenize(query)
        if not terms:
            return []
        scores = self.bm25.get_scores(terms)
        if "consolidat" in terms:  # prefer the consolidated statements when asked
            for i, c in enumerate(self.chunks):
                if c["section"] == "consolidated_statements":
                    scores[i] *= 1.3
        results = []
        per_company = max(2, k // len(companies)) if len(companies) > 1 else k
        for company in companies:
            idx = self.by_company.get(company, [])
            best = sorted(idx, key=lambda i: scores[i], reverse=True)[:per_company]
            for i in best:
                if scores[i] > 0:
                    results.append({**self.chunks[i], "score": float(scores[i])})
        results.sort(key=lambda c: c["score"], reverse=True)
        return results[: max(k, per_company * len(companies))]


@lru_cache(maxsize=1)
def load_index() -> Index:
    if not CHUNKS_PATH.exists():
        raise FileNotFoundError(
            f"{CHUNKS_PATH} not found. Run `python -m src.ingest` first."
        )
    with CHUNKS_PATH.open(encoding="utf-8") as f:
        chunks = [json.loads(line) for line in f if line.strip()]
    return Index(chunks)


def idf(term: str) -> float:
    """Rarity of a term in the reports. Terms the reports never use score highest."""
    index = load_index()
    return index.bm25.idf.get(term, index.max_idf)


def retrieve(query: str, company: str | None = None, k: int = 8) -> list[dict]:
    index = load_index()
    if company:
        companies = [company]
    else:
        companies = companies_in(query) or [r["company"] for r in REPORTS]
    return index.search(query, companies, k)
