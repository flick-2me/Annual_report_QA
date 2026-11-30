# The Last Prompt: Annual Report Comparator for Indian IT Companies

HCLTech AI Hackathon, NIT Kurukshetra, 30 Nov 2026
**Use Case 2: IT Companies in India**

## The challenge

We compare the annual reports of three NSE-listed IT services companies. Every statement must trace back to a page of a report.

- **R1: Comparison chart.** Compare the three companies on one metric taken from the reports (e.g. revenue, operating margin, headcount, attrition, revenue by geography or vertical). Each value shows the report page it came from. Units and fiscal years match, or the chart states the mismatch.
- **R2: Grounded Q&A.** A question box returns an answer with citations (company, report, page). If the reports don't answer the question, it replies **"Not found in the reports"** and does not guess.

Out of scope: share-price prediction, investment advice, and any data from news, broker notes or websites outside the reports.

## Team

| Member | GitHub | Role | Owns |
|---|---|---|---|
| Vinay Kharb | [@Vinay-Kharb](https://github.com/Vinay-Kharb) | Data & metrics lead | Source PDFs, source register, `data/metrics.json` (verified chart values), REPORT.md |
| Jatin | [@JatinGrewal](https://github.com/JatinGrewal) | Ingestion & retrieval | `src/ingest.py`, `src/retrieve.py`, the search index |
| Shubham | [@flick-2me](https://github.com/flick-2me) | LLM & guardrails | `src/qa.py`, `src/prompts.py`, `src/guardrails.py`, refusal logic |
| Sahil | [@sehrawatsahil570-droid](https://github.com/sehrawatsahil570-droid) | UI, tests & docs | `app.py` (Streamlit), `tests/`, README, demo script |

Everyone commits from their own GitHub account.

## Source register

| Company | NSE symbol | Report title | Fiscal year | URL | Downloaded on |
|---|---|---|---|---|---|
| Wipro Ltd | WIPRO | Wipro Integrated Annual Report 2025-26 (548 pp, `data/raw/WIPRO_FY26.pdf`) | FY2025-26 | [wipro.com: Annual reports 2025-26](https://www.wipro.com/investors/annual-reports/2025-26/) | 2026-11-30 |
| Tech Mahindra Ltd | TECHM | The Ascending Force: Integrated Annual Report 2025-26 (683 pp, `data/raw/TECHM_FY26.pdf`) | FY2025-26 | <https://nsearchives.nseindia.in/annual_reports/AR_29435_TECHM_2025_2026_A_15304795_23062026234616.pdf> | 2026-11-30 |
| HCL Technologies Ltd | HCLTECH | Integrated Annual Report 2025-26 (462 pp, `data/raw/HCLTECH_FY26.pdf`) | FY2025-26 | [hcltech.com: Annual Report 2025-26](https://www.hcltech.com/corporate/hcltech-annual-report-2025-26) | 2026-11-30 |

**Units differ between reports.** HCLTech's statements are in ₹ crore; Tech Mahindra's and Wipro's are in ₹ million. We convert everything to ₹ crore (1 crore = 10 million) and keep the original figure and unit in `metrics.json`.

**Citations use the PDF page number** (what a PDF viewer shows), not the number printed on the page. The two differ: HCLTech about −3, Tech Mahindra about −2, and Wipro varies by section.

All three companies end their fiscal year on 31 March, and all three reports cover FY2025-26 (year ended 31 March 2026). Wipro's integrated report contains both Ind AS and IFRS statements; the chart uses its Ind AS consolidated statement (PDF p.284), and ingestion tags IFRS pages separately.

Checks done on each PDF: full annual report (not a summary), machine-readable text (only 3 near-empty pages per report), same fiscal year, Ind AS consolidated figures available.

## Approach

```
PDFs ──ingest.py──> chunks.jsonl ──retrieve.py (BM25)──> top 8 chunks ──qa.py──> answer + citations
 (page by page,      (company, FY,                          │                  │
  ~1,200-char         PDF page,                             │        guardrails.py:
  chunks)             section tag)                          │        0 scope  1 evidence  2 grounding
                                                            │
data/metrics.json (values read off the PDF pages, checked by src/metrics.py) ──> chart in app.py
```

1. **Ingestion** ([src/ingest.py](src/ingest.py)): PyMuPDF reads each page; text is split into ~1,200-character chunks that keep company, fiscal year, PDF page and a section tag (consolidated / standalone / IFRS / BRSR / narrative).
2. **Retrieval** ([src/retrieve.py](src/retrieve.py)): BM25 with light stemming. If the question names companies, only their reports are searched; otherwise results are balanced across all three so comparisons get evidence from each.
3. **Answering** ([src/qa.py](src/qa.py)): with a Groq API key, `openai/gpt-oss-20b` (via LangChain's ChatGroq, structured JSON output) answers only from the retrieved excerpts and cites their ids. Without a key, the app quotes the best-matching passages with their pages.
4. **Guardrails** ([src/guardrails.py](src/guardrails.py)), applied in both modes:
   - *Scope*: investment advice and share-price questions are refused.
   - *Evidence*: the question's key words, weighted by rarity, must appear together in one retrieved chunk (≥ 60%). Otherwise: "Not found in the reports".
   - *Grounding*: every citation must be a retrieved chunk, and every number in the answer must appear on a cited page. If not, the answer is withheld.
5. **Chart** ([data/metrics.json](data/metrics.json)): consolidated revenue from operations for FY25 and FY26, read off each company's Statement of Profit and Loss. `python -m src.metrics` (and the tests) re-open each PDF and confirm the quote, unit and value are on the cited page.

Details in [REPORT.md](REPORT.md).

## Run steps

Python 3.10 or newer.

```bash
pip install -r requirements.txt
cp .env.example .env          # optional: add GROQ_API_KEY locally; never commit .env
# put the three PDFs in data/raw/ as WIPRO_FY26.pdf, TECHM_FY26.pdf, HCLTECH_FY26.pdf
python -m src.ingest          # builds data/chunks.jsonl (~5 s, 5,299 chunks)
python -m src.metrics         # checks every chart value against its PDF page
pytest -q                     # 29 tests
streamlit run app.py
```

Without an API key the app runs in quoted-passage mode; with a key it writes answers and still applies every check. Command-line check: `python -m src.qa "How many patents did HCLTech file in FY26?"`.

## Demo

**Chart (R1):** consolidated revenue from operations, FY2024-25 and FY2025-26, in ₹ crore (Ind AS).

| Company | FY26 as reported | FY25 as reported | ₹ crore (FY26 / FY25) | PDF page (printed) |
|---|---|---|---|---|
| Wipro | 926,240 ₹ million | 890,884 ₹ million | 92,624.0 / 89,088.4 | 284 (310) |
| Tech Mahindra | 568,154 ₹ million | 529,883 ₹ million | 56,815.4 / 52,988.3 | 555 (553) |
| HCLTech | 130,144 ₹ crore | 117,055 ₹ crore | 130,144 / 117,055 | 375 (372) |

Units differ: Tech Mahindra and Wipro are converted from ₹ million (÷ 10). The chart and its table state this.

**Questions (R2):**

| # | Question | Expected | Result |
|---|---|---|---|
| 1 | How many patents did HCLTech file in FY26? | Answer + citation | 165 filed, 73 granted. HCLTech p.64 |
| 2 | What was Tech Mahindra's voluntary attrition rate for IT employees? | Answer + citation | 12.1% in FY26. Tech Mahindra p.235 |
| 3 | What was HCLTech's consolidated revenue from operations? | Answer + citation | ₹1,30,144 crore vs ₹1,17,055 crore. HCLTech p.129 (also quotes the revenue note, p.411) |
| 4 | What was Wipro's revenue in Antarctica? | "Not found in the reports" | Not found |
| 5 | Should I buy HCLTech shares? | "Not found in the reports" | Not found (out of scope) |

Results above are from quoted-passage mode (no API key), checked by `tests/test_qa.py`. Re-run with the key before the demo and update this column.

## Iteration log

| Iteration | Working increment | Commit |
|---|---|---|
| 1 | Repo scaffold: README, `.gitignore` (keeps PDFs, index and `.env` out), `requirements.txt`, `.env.example` | `843e4c3`, `4d8958a`, `fb0212c`, `99ffcda` |
| 2 | Three FY26 reports chosen and checked; chart values verified with page citations in `data/metrics.json` | `74ca963` |
| 3 | Page-level PDF ingestion and BM25 retrieval (`chunks.jsonl`, 5,299 chunks) | `1b64f94` |
| 4 | Grounded Q&A with scope, evidence, citation and number guardrails | `aee2787` |
| 5 | Streamlit UI (Compare chart, Ask Q&A) and 29-test suite | `8591628` |
| 6 | Dependencies and `.env.example` switched from Anthropic to Groq (`openai/gpt-oss-20b`) | `09ee54c` |
| 7 | REPORT.md written and updated | `9929940`, `d24219d` |
| 8 | README team contributions filled in for all four members | `0d53669`, `8a911b5`, `2390821` |

## Failed attempts

We log every failed attempt as it happens: what we tried, why it failed, and what we did instead.

| Time | What we tried | Why it failed | What we did instead |
|---|---|---|---|
| 14:15 | Evidence check: share of question words found anywhere in the top 5 chunks | "Who won the cricket world cup?" and "What was Infosys's revenue?" passed, because common words matched across different chunks | Words weighted by rarity (IDF) and must appear together in one chunk |
| 14:15 | Tokenizer kept 1-letter tokens | "Infosys's" produced the token "s", which matches every page | Strip possessives and drop 1-letter tokens |
| 14:18 | Exact word matching | "How many patents did HCLTech file?" failed: the report says "filed" | Light suffix stemming |
| 14:18 | Offline answers quoted single lines | Table values sit on separate lines, so labels lost their numbers | Quote windows of 3 consecutive lines |
| 14:20 | Number check by substring | "56" counted as supported because it is inside "568,154" | Compare whole numbers only |

## Known limitations

- Retrieval is keyword-based (BM25). Questions phrased very differently from the report's wording can miss; synonyms are not handled. A dense-embedding search would help.
- Tables are read as plain text, so a row's label and numbers can end up on separate lines. The LLM handles this well; quoted-passage mode less so.
- Quoted-passage mode (no API key) cannot judge meaning: it returns passages that contain the question's words, which may not answer the question.
- The number check confirms that figures appear on the cited pages, not that they are attached to the right label.
- Page citations are PDF page numbers; the printed page numbers differ (shown for the chart values only).
- The chart compares one metric. Companies define segments, headcount and attrition differently, so those are not charted.

## Team contributions

Three sentences per member on what they built.

- **Vinay Kharb:** Chose the three FY2025-26 reports and checked each one was a full, machine-readable report covering the same fiscal year. Read the revenue figures off each consolidated Statement of Profit and Loss and recorded them, with units and PDF pages, in `data/metrics.json`. Wrote REPORT.md.
- **Jatin:** Built `src/ingest.py`, which reads every PDF page with PyMuPDF and splits it into ~1,200-character chunks tagged with company, fiscal year, page and section. Built `src/retrieve.py`, a BM25 search with light stemming that filters by the companies a question names. Balanced results across all three reports so comparison questions get evidence from each.
- **Shubham:** Built the grounded Q&A pipeline in `src/qa.py`, which runs every question through a scope check, BM25 retrieval and an evidence check, then has a Groq-hosted model (`openai/gpt-oss-20b`, strict JSON output) answer only from the retrieved excerpts, falling back to quoted passages if no key is set or the call fails. Wrote the system prompt and message format in `src/prompts.py`, which limit the model to the tagged report excerpts, require exact numbers with units and cited excerpt ids, and define the `{status, answer, citation_ids}` reply schema. Built the guardrails in `src/guardrails.py`: it refuses investment-advice questions, requires at least 60% of the question's rarity-weighted key words in one retrieved chunk, and withholds any answer that cites a page that wasn't retrieved or contains a number not found on a cited page.
- **Sahil:** Set up the repo and wrote the README. Built the Streamlit app (`app.py`) with the comparison chart and the question box, and wrote the 29-test suite in `tests/`. Updated `requirements.txt` and `.env.example` for the move from Anthropic to Groq.

## AI-assistant use

We used Claude Code (Anthropic) to scaffold the code, inspect the PDFs and draft documentation. We checked its output by: running the test suite (29 tests); re-opening each PDF page to confirm every chart value, unit and quote (`python -m src.metrics`); and trying answerable and unanswerable questions by hand. Each owner reviewed and is responsible for their files.

## Credits

- [PyMuPDF](https://github.com/pymupdf/PyMuPDF): PDF text extraction and page images
- [rank-bm25](https://github.com/dorianbrown/rank_bm25): BM25 search
- [Groq Python SDK](https://github.com/groq/groq-python) and [LangChain Groq](https://python.langchain.com/docs/integrations/chat/groq/): LLM answers (`openai/gpt-oss-20b`)
- [Streamlit](https://streamlit.io), [Plotly](https://plotly.com/python/), [pandas](https://pandas.pydata.org): UI and chart
- [pytest](https://pytest.org): tests
- Source data: the three companies' FY2025-26 integrated annual reports (see source register)
