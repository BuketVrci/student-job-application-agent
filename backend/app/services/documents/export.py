import io

from docx import Document as DocxDocument
from weasyprint import HTML


def render_pdf(content: str, title: str) -> bytes:
    paragraphs = "".join(f"<p>{_escape(line)}</p>" for line in content.splitlines() if line.strip())
    html = f"""
    <html>
    <head><meta charset="utf-8"><style>
        body {{ font-family: sans-serif; font-size: 11pt; line-height: 1.5; margin: 2cm; }}
        h1 {{ font-size: 14pt; }}
        p {{ margin: 0 0 0.6em 0; }}
    </style></head>
    <body><h1>{_escape(title)}</h1>{paragraphs}</body>
    </html>
    """
    return HTML(string=html).write_pdf()


def render_docx(content: str) -> bytes:
    document = DocxDocument()
    for line in content.splitlines():
        if line.strip():
            document.add_paragraph(line)
    buffer = io.BytesIO()
    document.save(buffer)
    return buffer.getvalue()


def _escape(text: str) -> str:
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
