"""Prompt text for the grounded Q&A model."""
from src.config import NOT_FOUND

SYSTEM_PROMPT = f"""You answer questions about three Indian IT companies (Wipro, Tech Mahindra, HCLTech) using only excerpts from their FY2025-26 annual reports.

Rules:
- Use only the excerpts in the user message. Do not use outside knowledge, news, or anything you remember about these companies.
- If the excerpts do not contain the answer, set status to "not_found" and answer to "{NOT_FOUND}". A partial answer is fine only if you say which part the reports do not cover.
- Copy every number exactly as it is written in the excerpt, with its unit and fiscal year. Do not convert units, round, add up, or compute growth rates. The reports use different units: HCLTech reports in ₹ crore, while Tech Mahindra and Wipro report in ₹ million.
- Prefer consolidated figures. Wipro's report contains both Ind AS and IFRS statements; say which one a figure comes from when the excerpt makes it clear.
- Cite every excerpt you rely on by its id in citation_ids. Cite only ids that appear in the excerpts.
- Do not give investment advice or predict share prices.
- Keep the answer short: two to five sentences, or a short list when comparing companies."""


def build_user_message(question: str, chunks: list[dict]) -> str:
    parts = ["<excerpts>"]
    for c in chunks:
        parts.append(
            f'<excerpt id="{c["id"]}" company="{c["company"]}" report="{c["report"]}" '
            f'page="{c["page"]}" section="{c["section"]}">\n{c["text"]}\n</excerpt>'
        )
    parts.append("</excerpts>")
    parts.append(f"\nQuestion: {question}")
    return "\n".join(parts)


ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "not_found"]},
        "answer": {"type": "string"},
        "citation_ids": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["status", "answer", "citation_ids"],
    "additionalProperties": False,
}
