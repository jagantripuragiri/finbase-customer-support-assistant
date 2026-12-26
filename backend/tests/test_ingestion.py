"""PDF extraction, cleaning, structure parsing and chunking."""

from collections import defaultdict

from app.config import DOCUMENT_CATALOG
from app.services.chunking import chunk_document, linearize_table
from app.services.preprocessing import clean_text


# ---------------------------------------------------------------- loading --

def test_all_six_documents_load_with_metadata(docs):
    assert sorted(d.source for d in docs) == sorted(DOCUMENT_CATALOG)
    for d in docs:
        assert d.page_count >= 25
        assert d.doc_code.startswith("FB-")
        assert d.effective_date == "October 1, 2026"
        assert d.category == DOCUMENT_CATALOG[d.source]["category"]
        assert any(e.kind == "table" for e in d.elements)


def test_tables_keep_header_value_alignment(docs):
    fd = next(d for d in docs if d.source == "sample_1.pdf")
    table = next(e for e in fd.elements if e.kind == "table" and e.rows[0][0] == "Tenure Bucket")
    row = next(r for r in table.rows if r[0] == "1 year to less than 2 years")
    assert row[1] == "7.50% p.a." and row[2] == "8.00% p.a."


# --------------------------------------------------------------- cleaning --

def test_rupee_glyph_restored_without_changing_amounts():
    assert clean_text("salary of I25,000 credited") == "salary of ₹25,000 credited"
    assert clean_text("limit of I1,00,000 per day") == "limit of ₹1,00,000 per day"
    # A capital I that is not before a digit (or is inside a word) is untouched.
    assert clean_text("I have an IMPS ID9") == "I have an IMPS ID9"


def test_markdown_artifacts_removed():
    assert clean_text("rate of **0.50% p.a.** via `support@finbase.com`") == "rate of 0.50% p.a. via support@finbase.com"


def test_wrapped_lines_rejoined_and_headings_kept_separate(parsed):
    pl = parsed["sample_5.pdf"]
    node = next(s for s in pl.sections if s.sub_id == "6.2")
    assert node.sub_title == "Foreclosure Charges & Rules"
    texts = [b.text for b in node.blocks]
    assert any(t.startswith("• The applicable foreclosure charge is 3% of the outstanding principal if the loan is closed "
                            "prior to completing 24 months") for t in texts)


def test_no_raw_rupee_glyph_left(parsed):
    for p in parsed.values():
        for s in p.sections:
            for b in s.blocks:
                assert "I1," not in b.text and " I5" not in b.text


def test_annex_sections_after_faq_are_separate(parsed):
    kyc = parsed["sample_6.pdf"]
    annex = [s for s in kyc.sections if "EXT" in s.section_num]
    assert len(annex) == 3
    last_faq = [s for s in kyc.sections if s.is_faq][0].faqs[-1]
    assert "Extended Operational Protocol" not in last_faq.answer


# ------------------------------------------------------------------- FAQs --

def test_faq_copies_identical_except_codes(parsed):
    for p in parsed.values():
        faqs = [f for s in p.sections for f in s.faqs]
        assert len(faqs) == 100
        answers = defaultdict(set)
        for f in faqs:
            answers[f.question].add(f.answer)
            assert f.clause_ref, f"{p.doc.source} {f.faq_id} lost its clause reference"
        assert len(answers) == 10
        assert all(len(a) == 1 for a in answers.values())


# --------------------------------------------------------------- chunking --

def test_linearize_table():
    rows = [["Fee", "Neo", "Luxe"], ["Annual fee", "₹0", "₹999 + GST"]]
    assert linearize_table(rows) == ["- Annual fee: Neo = ₹0 | Luxe = ₹999 + GST"]


def test_chunks_have_traceable_metadata(parsed):
    required = {"source", "doc_title", "doc_code", "effective_date", "category", "section_num",
                "section_title", "section_path", "page_start", "page_end", "chunk_type"}
    all_ids = set()
    for p in parsed.values():
        chunks = chunk_document(p, 900, 120)
        for c in chunks:
            assert required <= set(c.metadata)
            assert c.metadata["page_start"] >= 1
            assert c.text.startswith("[") and c.body in c.text
            assert len(c.text) < 1600
            all_ids.add(c.id)
        assert sum(c.metadata["chunk_type"] == "faq" for c in chunks) == 10
    assert len(all_ids) == sum(len(chunk_document(p, 900, 120)) for p in parsed.values())


def test_faq_dedupe_preserves_every_clause_code(parsed):
    chunks = chunk_document(parsed["sample_5.pdf"], 900, 120)
    faq = next(c for c in chunks if c.metadata.get("faq_question", "").startswith("What is the foreclosure charge if I close my personal loan in 18"))
    assert faq.metadata["faq_occurrences"] == 10
    assert faq.metadata["clause_refs"].split(", ")[:2] == ["PL-REG-001", "PL-REG-011"]
    assert "3% of the outstanding principal" in faq.body


def test_small_tables_stay_in_one_chunk(parsed):
    chunks = chunk_document(parsed["sample_1.pdf"], 900, 120)
    rate_tables = [c for c in chunks if c.metadata["chunk_type"] == "table" and "Senior Citizen Rate" in c.text]
    assert len(rate_tables) == 1
    assert "1 year to less than 2 years: Regular Customer Rate (p.a.) = 7.50% p.a. | Senior Citizen Rate (60+ yrs) = 8.00% p.a." in rate_tables[0].body
