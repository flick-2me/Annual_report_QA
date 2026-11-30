import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.config import CHUNKS_PATH, RAW_DIR, REPORTS  # noqa: E402

PDFS_PRESENT = all((RAW_DIR / r["file"]).exists() for r in REPORTS)

needs_pdfs = pytest.mark.skipif(not PDFS_PRESENT, reason="report PDFs not in data/raw")


@pytest.fixture(scope="session")
def index_built():
    if not PDFS_PRESENT:
        pytest.skip("report PDFs not in data/raw")
    if not CHUNKS_PATH.exists():
        from src import ingest
        assert ingest.main() == 0
    return True
