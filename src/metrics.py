"""Load and check the curated chart values in data/metrics.json."""
import json
import re

from src.config import METRICS_PATH, RAW_DIR, REPORT_BY_COMPANY

UNIT_TO_CRORE = {"₹ crore": 1.0, "₹ million": 0.1}


def load_metrics() -> dict:
    with METRICS_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def check_entry(entry: dict) -> list[str]:
    """Return problems with one entry (empty list = OK).

    Checks that the quote and unit text are on the cited PDF page, that the
    value appears in the quote, and that the crore conversion is right.
    """
    import pymupdf

    problems = []
    report = REPORT_BY_COMPANY[entry["company"]]
    doc = pymupdf.open(RAW_DIR / report["file"])
    if not 1 <= entry["page"] <= doc.page_count:
        return [f"page {entry['page']} is outside the PDF"]
    page_text = _normalise(doc[entry["page"] - 1].get_text())
    if _normalise(entry["quote"]) not in page_text:
        problems.append("quote not found on the cited page")
    if entry.get("unit_quote") and _normalise(entry["unit_quote"]) not in page_text:
        problems.append("unit text not found on the cited page")
    if f"{entry['value']:,}" not in entry["quote"]:
        problems.append("value does not appear in the quote")
    factor = UNIT_TO_CRORE.get(entry["unit"])
    if factor is None:
        problems.append(f"unknown unit {entry['unit']}")
    elif abs(entry["value"] * factor - entry["value_crore"]) > 0.05:
        problems.append("value_crore does not match value x unit factor")
    return problems


if __name__ == "__main__":
    data = load_metrics()
    bad = 0
    for e in data["entries"]:
        issues = check_entry(e)
        status = "OK " if not issues else "BAD"
        bad += bool(issues)
        print(f"{status} {e['company']:<14} {e['fy']}  p.{e['page']:<4} {e['value']:>9,} {e['unit']}"
              f"  -> {e['value_crore']:>10,.1f} crore  {'; '.join(issues)}")
    raise SystemExit(1 if bad else 0)
