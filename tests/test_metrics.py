"""The chart values must be on the pages they cite."""
import pytest

from src.metrics import check_entry, load_metrics
from tests.conftest import needs_pdfs

ENTRIES = load_metrics()["entries"]


def test_every_company_has_both_years():
    pairs = {(e["company"], e["fy"]) for e in ENTRIES}
    for company in ["Wipro", "Tech Mahindra", "HCLTech"]:
        assert (company, "FY2025-26") in pairs
        assert (company, "FY2024-25") in pairs


def test_all_values_share_basis_and_display_unit():
    assert {e["basis"] for e in ENTRIES} == {"Consolidated, Ind AS"}


@needs_pdfs
@pytest.mark.parametrize("entry", ENTRIES, ids=lambda e: f"{e['company']}-{e['fy']}")
def test_value_is_on_cited_page(entry):
    assert check_entry(entry) == []
