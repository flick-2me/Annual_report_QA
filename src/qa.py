"""Grounded question answering.

    answer(question) -> {
        "status": "answered" | "not_found",
        "answer": str,
        "citations": [{"company", "report", "page", "chunk_id", "snippet"}],
        "mode": "llm" | "extractive",
        "reason": str,   # why we refused, for the UI and logs
    }

With GROQ_API_KEY set, a Groq-hosted model (via LangChain's ChatGroq) writes
the answer from retrieved excerpts.
Without it, the app still works: it quotes the best-matching sentences.
Either way, the guardrails decide whether the answer is shown.
"""
import json
import os
import re
from pathlib import Path

from src import guardrails
from src.config import NOT_FOUND
from src.prompts import ANSWER_SCHEMA, SYSTEM_PROMPT, build_user_message
from src.retrieve import content_terms, idf, retrieve, stem, tokenize

ENV_PATH = Path(__file__).resolve().parent.parent / ".env"
DEFAULT_MODEL = "openai/gpt-oss-20b"


def _setting(name: str, default: str = "") -> str:
    """Read a setting from .env on every call, so editing .env takes effect
    without restarting the app. A value exported in the shell is used only
    when .env does not set one."""
    try:
        from dotenv import dotenv_values
        file_values = dotenv_values(ENV_PATH)
    except ImportError:
        file_values = {}
    return (file_values.get(name) or os.getenv(name) or default).strip()


def model_name() -> str:
    return _setting("GROQ_MODEL", DEFAULT_MODEL)
TOP_K = 8


def _citation(chunk: dict, snippet: str | None = None) -> dict:
    text = snippet or chunk["text"]
    return {
        "company": chunk["company"],
        "report": chunk["report"],
        "page": chunk["page"],
        "section": chunk["section"],
        "chunk_id": chunk["id"],
        "snippet": text[:400],
    }


def _not_found(reason: str, mode: str) -> dict:
    return {"status": "not_found", "answer": NOT_FOUND, "citations": [],
            "mode": mode, "reason": reason}


def llm_available() -> bool:
    return bool(_setting("GROQ_API_KEY"))


# ---------------------------------------------------------------- LLM path

def _ask_llm(question: str, chunks: list[dict]) -> dict:
    from langchain_core.messages import HumanMessage, SystemMessage
    from langchain_groq import ChatGroq

    model = ChatGroq(model_name=model_name(), api_key=_setting("GROQ_API_KEY"))
    # Groq structured output: the reply must match ANSWER_SCHEMA exactly.
    model = model.bind(response_format={
        "type": "json_schema",
        "json_schema": {"name": "grounded_answer", "strict": True, "schema": ANSWER_SCHEMA},
    })
    response = model.invoke([
        SystemMessage(content=SYSTEM_PROMPT),
        HumanMessage(content=build_user_message(question, chunks)),
    ])
    return json.loads(response.content)


def _llm_answer(question: str, chunks: list[dict]) -> dict:
    import groq

    try:
        raw = _ask_llm(question, chunks)
    except (groq.GroqError, json.JSONDecodeError) as e:  # GroqError also covers a missing key
        # Fall back to quoting rather than failing the demo.
        result = _extractive_answer(question, chunks)
        result["reason"] = f"LLM call failed ({type(e).__name__}); showing quoted text instead."
        return result

    if raw.get("status") != "answered":
        return _not_found("The model found no answer in the retrieved excerpts.", "llm")

    cited = guardrails.valid_citations(raw.get("citation_ids", []), chunks)
    if not cited:
        return _not_found("The answer cited no retrieved page, so it was withheld.", "llm")

    bad = guardrails.unsupported_numbers(raw["answer"], [c["text"] for c in cited])
    if bad:
        return _not_found(
            f"The answer contained numbers not on the cited pages ({', '.join(sorted(bad))}), "
            "so it was withheld.", "llm")

    return {"status": "answered", "answer": raw["answer"],
            "citations": [_citation(c) for c in cited], "mode": "llm", "reason": ""}


# ---------------------------------------------------------- extractive path

# Offline mode has no model to judge relevance, so each quoted passage must
# itself cover most of the question.
MIN_PASSAGE_COVERAGE = 0.8

QUANT_CUES = {"how", "many", "much", "what", "rate", "number", "total", "revenue", "percentage",
              "margin", "profit", "headcount", "attrition", "count", "amount", "value"}


def _passages(text: str, width: int = 3) -> list[str]:
    """Windows of a few consecutive lines. Table cells sit on separate lines
    in the PDF text, so a window keeps a label next to its figures."""
    lines = [ln.strip(" |") for ln in text.split("\n") if ln.strip(" |")]
    out = []
    for i in range(len(lines)):
        window = " | ".join(lines[i:i + width])
        if len(window) > 30:
            out.append(window[:300])
    return out


def _extractive_answer(question: str, chunks: list[dict], max_quotes: int = 3) -> dict:
    terms = set(content_terms(question))
    weights = {t: idf(t) for t in terms}
    wants_number = bool(set(tokenize(question)) & {stem(w) for w in QUANT_CUES})

    scored = []
    for rank, c in enumerate(chunks):
        for passage in _passages(c["text"]):
            words = set(tokenize(passage))
            covered = sum(weights[t] for t in terms & words)
            if not covered:
                continue
            score = covered * (1.25 if wants_number and re.search(r"\d", passage) else 1.0)
            scored.append((score - 0.01 * rank, passage, c, covered))
    total = sum(weights.values()) or 1.0
    scored = [x for x in scored if x[3] / total >= MIN_PASSAGE_COVERAGE]
    if not scored:
        return _not_found("No single passage in the top pages covers the question.", "extractive")
    scored.sort(key=lambda x: x[0], reverse=True)

    companies = {c["company"] for c in chunks}
    quotes, citations, seen_text, seen_company, seen_chunks = [], [], set(), set(), set()
    for _, passage, chunk, _ in scored:
        key = re.sub(r"\W+", "", passage.lower())[:80]
        if key in seen_text or chunk["id"] in seen_chunks:
            continue
        # one quote per company first, so a comparison covers every report
        if chunk["company"] in seen_company and len(seen_company) < len(companies):
            continue
        seen_text.add(key)
        seen_chunks.add(chunk["id"])
        seen_company.add(chunk["company"])
        quotes.append(f'{chunk["company"]} (p. {chunk["page"]}): "{passage}"')
        citations.append(_citation(chunk, passage))
        if len(quotes) >= max_quotes:
            break
    return {"status": "answered", "answer": "\n\n".join(quotes), "citations": citations,
            "mode": "extractive", "reason": ""}


# ------------------------------------------------------------------ entry

def answer(question: str, use_llm: bool | None = None) -> dict:
    question = (question or "").strip()
    use_llm = llm_available() if use_llm is None else use_llm
    mode = "llm" if use_llm else "extractive"

    if not question:
        return _not_found("Empty question.", mode)
    if guardrails.is_out_of_scope(question):
        return _not_found("Investment advice and share-price prediction are out of scope.", mode)

    chunks = retrieve(question, k=TOP_K)
    if not guardrails.has_enough_evidence(question, chunks):
        return _not_found("The reports do not contain enough of the question's key terms.", mode)

    return _llm_answer(question, chunks) if use_llm else _extractive_answer(question, chunks)


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "What was HCLTech's revenue from operations?"
    print(json.dumps(answer(q), indent=2, ensure_ascii=False))
