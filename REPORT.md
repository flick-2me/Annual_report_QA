# Report: Annual Report Comparator for Indian IT Companies

HCLTech AI Hackathon, NIT Kurukshetra, 30 Nov 2026. Use Case 2. Draft: owner Vinay Kharb; each section owner to review.

## 1. Problem

We compare the FY2025-26 annual reports of Wipro, Tech Mahindra and HCLTech. Two requirements:

- **R1:** a chart comparing one metric, each value traced to a report page, with units and fiscal years matched or the mismatch stated.
- **R2:** a question box that answers with citations (company, report, page), and replies "Not found in the reports" instead of guessing.

## 2. Sources

| Company | Report | PDF pages | Statement units |
|---|---|---|---|
| Wipro | Wipro Integrated Annual Report 2025-26 | 548 | ₹ million |
| Tech Mahindra | The Ascending Force: Integrated Annual Report 2025-26 | 683 | ₹ million |
| HCLTech | Integrated Annual Report 2025-26 | 462 | ₹ crore |

All three fiscal years end 31 March 2026. All three PDFs have machine-readable text. Wipro's report includes both Ind AS and IFRS statements; we use Ind AS so all three share a basis.

## 3. Comparison chart (R1)

**Metric:** revenue from operations, consolidated, Ind AS, FY2024-25 and FY2025-26.

We chose it because it appears in all three reports on a defined line of an audited statement, so judges can check it in seconds. Headcount and attrition are defined differently by each company (for example, IT-only vs total, voluntary vs total, LTM vs annualised quarterly), so comparing them would be misleading.

| Company | FY26 | FY25 | Unit as reported | ₹ crore FY26 / FY25 | PDF page | Printed page |
|---|---|---|---|---|---|---|
| Wipro | 926,240 | 890,884 | ₹ million | 92,624.0 / 89,088.4 | 284 | 310 |
| Tech Mahindra | 568,154 | 529,883 | ₹ million | 56,815.4 / 52,988.3 | 555 | 553 |
| HCLTech | 130,144 | 117,055 | ₹ crore | 130,144.0 / 117,055.0 | 375 | 372 |

**Unit handling:** values are stored as reported, with their unit, and converted to ₹ crore for the chart (1 crore = 10 million). The chart caption and table state the conversion.

**Verification:** `python -m src.metrics` opens each PDF at the cited page and checks that the quoted line, the unit text and the value are there, and that the crore conversion is right. The same check runs in `tests/test_metrics.py`.

## 4. Grounded Q&A (R2)

**Pipeline:** question → scope check → BM25 retrieval (top 8 chunks, filtered or balanced by company) → evidence check → answer (Groq API using GPT-OSS-20B, or quoted passages without a key) → citation and number checks → answer or "Not found in the reports".

**Chunks:** one or more per PDF page (~1,200 characters, 200 overlap), 5,299 in total. Each carries company, report, fiscal year, PDF page and a section tag.

**Model:** `openai/gpt-oss-20b` via Groq API with structured JSON output `{status, answer, citation_ids}`. The prompt limits the model to the excerpts, requires numbers copied exactly with units, and asks it to return `not_found` when the excerpts don't answer. Server-side refusal fallback is enabled.


**Guardrails:**

| Gate | Rule | On failure |
|---|---|---|
| Scope | Questions asking for investment advice or share-price prediction | Not found (out of scope) |
| Evidence | Rarity-weighted share of question words found together in one retrieved chunk ≥ 0.6 | Not found |
| Citation | Every cited id must be a retrieved chunk | Answer withheld |
| Numbers | Every number in the answer (fiscal-year labels excluded) must appear on a cited page | Answer withheld |

## 5. Evaluation

Automated (`pytest -q`, 29 tests, all passing):

- 5 unanswerable questions return "Not found in the reports" (Antarctica revenue, offices on Mars, cricket, Tesla, Infosys revenue).
- 3 answerable questions return the expected figure from the right company.
- With a stubbed model: a made-up number is blocked, a made-up citation is blocked, and a valid answer passes.
- All 6 chart values are found on their cited pages.

_To add on the day: the same questions with the live model, and timings._

## 6. Limitations and next steps

- Keyword retrieval misses synonyms; add embedding search (e.g. `bge-small` + FAISS) and merge the rankings.
- Table rows lose their structure in text extraction; a table extractor would improve figure lookup.
- The number check confirms a figure is on the cited page, not that it belongs to the right label.
- Quoted-passage mode cannot judge meaning; it is a fallback, not the main mode.

## 7. Team

| Member | Built |
|---|---|
| Vinay Kharb | Source PDFs, source register, `data/metrics.json`, this report |
| Jatin | `src/ingest.py`, `src/retrieve.py` |
| Shubhum | `src/qa.py`, `src/prompts.py`, `src/guardrails.py` |
| Sahil | `app.py`, `tests/`, README, demo |
