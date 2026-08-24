from paper_agent.pdf.processor import extract_pdf_text, count_tokens


def test_count_tokens():
    text = "This is a simple test."

    tokens = count_tokens(text)

    assert isinstance(tokens, int)
    assert tokens > 0


def test_extract_pdf_text_removes_references(tmp_path):
    import fitz

    pdf_path = tmp_path / "test.pdf"

    document = fitz.open()

    page = document.new_page()
    page.insert_text(
        (50, 50),
        "Introduction\n"
        "This is the main paper content.\n\n"
        "References\n"
        "Some reference that should be removed."
    )

    document.save(pdf_path)
    document.close()

    text = extract_pdf_text(str(pdf_path))

    assert "This is the main paper content." in text
    assert "Some reference that should be removed." not in text


def test_extract_pdf_text_empty_pdf(tmp_path):
    import fitz

    pdf_path = tmp_path / "empty.pdf"

    document = fitz.open()
    document.new_page()
    document.save(pdf_path)
    document.close()

    text = extract_pdf_text(str(pdf_path))

    assert text == ""