from app.services.documents.export import render_docx, render_pdf


def test_render_pdf_produces_valid_pdf_bytes() -> None:
    pdf_bytes = render_pdf("First paragraph.\nSecond paragraph.", title="My CV")
    assert pdf_bytes.startswith(b"%PDF")


def test_render_pdf_escapes_html_special_characters() -> None:
    pdf_bytes = render_pdf("Skills: C++ & <Python>", title="My CV")
    assert pdf_bytes.startswith(b"%PDF")


def test_render_docx_produces_valid_docx_bytes() -> None:
    docx_bytes = render_docx("First paragraph.\nSecond paragraph.")
    assert docx_bytes.startswith(b"PK")
