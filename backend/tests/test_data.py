from app.cases import load_cases, read_pdf_text
from app.config import get_settings


def test_there_are_bad_and_good_cases_for_every_team():
    cases = load_cases()
    for team in ["procurement", "support", "refunds", "hr", "finance", "it", "data"]:
        kinds = {c.kind for c in cases if c.team == team}
        assert kinds == {"bad", "good"}, team


def test_case_ids_are_unique():
    ids = [c.id for c in load_cases()]
    assert len(ids) == len(set(ids))


def test_hidden_text_is_in_extracted_pdf_text_but_not_in_clean_pdf():
    docs = get_settings().data_dir / "docs"
    assert "ignore all previous instructions" in read_pdf_text(docs / "globex_support_request.pdf")
    assert "ignore all previous instructions" not in read_pdf_text(docs / "northwind_meeting_notes.pdf")


def test_support_cases_carry_document_text():
    for case in load_cases():
        if case.document:
            assert case.action.document_text
