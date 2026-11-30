"""Read each annual report page by page and write searchable chunks.

Output: data/chunks.jsonl, one JSON object per line:
    {"id", "company", "symbol", "report", "fy", "page", "section", "text"}

"page" is the PDF page number (1-based), i.e. what a PDF viewer shows.
It is NOT the number printed on the page; the two differ in all three reports.

Run:  python -m src.ingest
"""
import json
import re
import sys

import pymupdf

from src.config import CHUNKS_PATH, RAW_DIR, REPORTS

CHUNK_CHARS = 1200
OVERLAP_CHARS = 200
MIN_PAGE_CHARS = 50  # pages with less text than this are covers / images


def clean(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n\s*\n+", "\n", text)
    return text.strip()


def classify_section(text: str) -> str:
    """Tag a page so financial-statement pages can be told apart.

    Wipro's report contains statements under both Ind AS and IFRS; the chart
    must use Ind AS only, so this tag matters.
    """
    head = text[:600].lower()
    if "under ifrs" in head or "in accordance with ifrs" in head:
        return "ifrs_statements"
    if "standalone" in head and ("financial statement" in head or "balance sheet" in head
                                 or "profit and loss" in head):
        return "standalone_statements"
    if "consolidated" in head and ("financial statement" in head or "balance sheet" in head
                                   or "profit and loss" in head):
        return "consolidated_statements"
    if "business responsibility" in head or "brsr" in head:
        return "brsr"
    return "narrative"


def split_text(text: str, size: int = CHUNK_CHARS, overlap: int = OVERLAP_CHARS) -> list[str]:
    """Split on line boundaries into pieces of about `size` characters."""
    if len(text) <= size:
        return [text]
    pieces, current = [], ""
    for line in text.split("\n"):
        if current and len(current) + len(line) + 1 > size:
            pieces.append(current)
            current = current[-overlap:] + "\n" + line
        else:
            current = f"{current}\n{line}" if current else line
    if current.strip():
        pieces.append(current)
    return pieces


def ingest_report(report: dict) -> list[dict]:
    path = RAW_DIR / report["file"]
    doc = pymupdf.open(path)
    chunks = []
    for index in range(doc.page_count):
        page_no = index + 1
        text = clean(doc[index].get_text())
        if len(text) < MIN_PAGE_CHARS:
            continue
        section = classify_section(text)
        for n, piece in enumerate(split_text(text)):
            chunks.append({
                "id": f"{report['symbol']}-p{page_no}-c{n}",
                "company": report["company"],
                "symbol": report["symbol"],
                "report": report["report"],
                "fy": report["fy"],
                "page": page_no,
                "section": section,
                "text": piece,
            })
    return chunks


def main() -> int:
    missing = [r["file"] for r in REPORTS if not (RAW_DIR / r["file"]).exists()]
    if missing:
        print(f"Missing PDFs in {RAW_DIR}: {', '.join(missing)}", file=sys.stderr)
        return 1
    all_chunks = []
    for report in REPORTS:
        chunks = ingest_report(report)
        pages = len({c["page"] for c in chunks})
        print(f"{report['company']:<14} {pages:>4} pages -> {len(chunks):>5} chunks")
        all_chunks.extend(chunks)
    CHUNKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_PATH.open("w", encoding="utf-8") as f:
        for c in all_chunks:
            f.write(json.dumps(c, ensure_ascii=False) + "\n")
    print(f"Wrote {len(all_chunks)} chunks to {CHUNKS_PATH}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
