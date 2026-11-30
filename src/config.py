"""Shared paths and the list of reports. Every other module reads from here."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
CHUNKS_PATH = ROOT / "data" / "chunks.jsonl"
METRICS_PATH = ROOT / "data" / "metrics.json"

NOT_FOUND = "Not found in the reports"

# One entry per report. "company" is the display name used in citations.
REPORTS = [
    {
        "symbol": "WIPRO",
        "company": "Wipro",
        "report": "Wipro Integrated Annual Report 2025-26",
        "fy": "FY2025-26",
        "file": "WIPRO_FY26.pdf",
        "aliases": ["wipro"],
    },
    {
        "symbol": "TECHM",
        "company": "Tech Mahindra",
        "report": "Tech Mahindra Integrated Annual Report 2025-26",
        "fy": "FY2025-26",
        "file": "TECHM_FY26.pdf",
        "aliases": ["tech mahindra", "techm", "tech m", "tml"],
    },
    {
        "symbol": "HCLTECH",
        "company": "HCLTech",
        "report": "HCLTech Integrated Annual Report 2025-26",
        "fy": "FY2025-26",
        "file": "HCLTECH_FY26.pdf",
        "aliases": ["hcltech", "hcl tech", "hcl technologies", "hcl"],
    },
]

REPORT_BY_COMPANY = {r["company"]: r for r in REPORTS}
