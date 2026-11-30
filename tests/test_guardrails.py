"""Unit tests for the grounding checks. No PDFs or API key needed."""
from src import guardrails


def test_out_of_scope_questions_are_caught():
    for q in ["Should I buy Wipro shares?", "What is HCLTech's target price?",
              "Predict the share price of Tech Mahindra", "Is Wipro a good investment?"]:
        assert guardrails.is_out_of_scope(q), q


def test_normal_questions_are_in_scope():
    for q in ["What was Wipro's revenue?", "How many employees does HCLTech have?",
              "What is Tech Mahindra's dividend per share?"]:
        assert not guardrails.is_out_of_scope(q), q


def test_numbers_must_come_from_cited_text():
    cited = ["Revenue from operations 3.19 130,144 117,055"]
    assert guardrails.unsupported_numbers("Revenue was ₹130,144 crore in FY26.", cited) == set()
    assert guardrails.unsupported_numbers("Revenue was ₹1,30,144 crore.", cited) == set()
    assert guardrails.unsupported_numbers("Revenue grew 11.2% to ₹130,144 crore.", cited) == {"11.2"}


def test_fiscal_year_labels_are_not_treated_as_figures():
    cited = ["Revenue 568,154"]
    answer = "In FY2025-26 (FY26, year ended March 2026) revenue was ₹568,154 million."
    assert guardrails.unsupported_numbers(answer, cited) == set()


def test_partial_number_match_is_not_enough():
    # "56" is inside "568,154" but is not a figure on the page
    assert guardrails.unsupported_numbers("Margin was 56%.", ["Revenue 568,154"]) == {"56"}


def test_only_retrieved_chunks_can_be_cited():
    retrieved = [{"id": "WIPRO-p284-c0"}, {"id": "TECHM-p555-c0"}]
    cited = guardrails.valid_citations(["TECHM-p555-c0", "MADE-UP-p1", "TECHM-p555-c0"], retrieved)
    assert [c["id"] for c in cited] == ["TECHM-p555-c0"]
