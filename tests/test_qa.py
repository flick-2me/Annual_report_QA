"""End-to-end checks of retrieval and answering.

The LLM is replaced with a stub, so these run offline and cost nothing.
"""
import pytest

from src import qa
from src.config import NOT_FOUND
from src.retrieve import companies_in, retrieve


def test_company_detection():
    assert companies_in("What is Wipro's revenue?") == ["Wipro"]
    assert set(companies_in("Compare TechM and HCL Tech")) == {"Tech Mahindra", "HCLTech"}
    assert companies_in("Which company has the most employees?") == []


@pytest.mark.parametrize("question", [
    "What was Wipro's revenue in Antarctica?",
    "How many offices does Wipro have on Mars?",
    "Who won the cricket world cup?",
    "What is the price of a Tesla car?",
    "What was Infosys's revenue?",
])
def test_unanswerable_questions_return_not_found(index_built, question):
    result = qa.answer(question, use_llm=False)
    assert result["status"] == "not_found"
    assert result["answer"] == NOT_FOUND
    assert result["citations"] == []


def test_investment_advice_is_refused(index_built):
    result = qa.answer("Should I buy HCLTech shares?", use_llm=False)
    assert result["status"] == "not_found"
    assert "out of scope" in result["reason"].lower()


def test_retrieval_respects_company(index_built):
    chunks = retrieve("Tech Mahindra voluntary attrition")
    assert chunks and all(c["company"] == "Tech Mahindra" for c in chunks)


@pytest.mark.parametrize("question,company,expected", [
    ("How many patents did HCLTech file in FY26?", "HCLTech", "165"),
    ("What was Tech Mahindra's voluntary attrition rate for IT employees?", "Tech Mahindra", "12.1%"),
    ("What was HCLTech's consolidated revenue from operations?", "HCLTech", "1,30,144"),
])
def test_answerable_questions_cite_the_right_report(index_built, question, company, expected):
    result = qa.answer(question, use_llm=False)
    assert result["status"] == "answered"
    assert expected in result["answer"]
    assert result["citations"][0]["company"] == company
    assert all(c["page"] >= 1 for c in result["citations"])


# ---- LLM path with a stubbed model: the guardrails must still hold ----

def _stub(monkeypatch, raw):
    monkeypatch.setattr(qa, "_ask_llm", lambda question, chunks: raw(chunks))


def test_llm_answer_with_valid_citation_is_shown(index_built, monkeypatch):
    def raw(chunks):
        top = next(c for c in chunks if "165" in c["text"])
        return {"status": "answered", "answer": "HCLTech filed 165 patents in FY26.",
                "citation_ids": [top["id"]]}
    _stub(monkeypatch, raw)
    result = qa.answer("How many patents did HCLTech file in FY26?", use_llm=True)
    assert result["status"] == "answered"
    assert result["citations"][0]["page"] == 64


def test_llm_number_not_on_cited_page_is_blocked(index_built, monkeypatch):
    def raw(chunks):
        return {"status": "answered", "answer": "HCLTech filed 999 patents.",
                "citation_ids": [chunks[0]["id"]]}
    _stub(monkeypatch, raw)
    result = qa.answer("How many patents did HCLTech file in FY26?", use_llm=True)
    assert result["status"] == "not_found"
    assert "999" in result["reason"]


def test_llm_invented_citation_is_blocked(index_built, monkeypatch):
    _stub(monkeypatch, lambda chunks: {"status": "answered", "answer": "Some text.",
                                       "citation_ids": ["WIPRO-p9999-c0"]})
    result = qa.answer("How many patents did HCLTech file in FY26?", use_llm=True)
    assert result["status"] == "not_found"


def test_llm_not_found_is_passed_through(index_built, monkeypatch):
    _stub(monkeypatch, lambda chunks: {"status": "not_found", "answer": NOT_FOUND,
                                       "citation_ids": []})
    result = qa.answer("How many patents did HCLTech file in FY26?", use_llm=True)
    assert result["answer"] == NOT_FOUND
