
import pymupdf
from docx import Document

from app.services.document_extraction_service import extract_pdf_text

from io import BytesIO
from docx import Document

from app.services.document_extraction_service import extract_docx_text
from app.services.document_extraction_service import extract_txt_text
from app.services.document_extraction_service import extract_document_text
from app.services.document_chunking_service import chunk_document
def create_test_pdf() -> bytes:
    """Create a small two-page PDF in memory."""
    pdf = pymupdf.open()

    page1 = pdf.new_page()
    page1.insert_text((72, 72), "Company refund policy")

    page2 = pdf.new_page()
    page2.insert_text((72, 72), "Product replacement policy")

    pdf_bytes = pdf.tobytes()
    pdf.close()

    return pdf_bytes


def test_extract_pdf_text():
    pdf_bytes = create_test_pdf()

    result = extract_pdf_text(pdf_bytes)

    assert len(result) == 2
    assert result[0]["page_number"] == 1
    assert "Company refund policy" in result[0]["text"]
    assert result[1]["page_number"] == 2
    assert "Product replacement policy" in result[1]["text"]


def test_extract_empty_pdf():
    try:
        extract_pdf_text(b"")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "empty" in str(exc).lower()

from docx import Document


def extract_docx_text(file_bytes: bytes) -> list[dict]:
    """
    Extract text from a DOCX document.

    DOCX page numbers are not reliably available through python-docx,
    so page_number is None.
    """
    if not file_bytes:
        raise ValueError("DOCX file is empty.")

    try:
        document = Document(BytesIO(file_bytes))

        text_parts = []

        for paragraph in document.paragraphs:
            text = paragraph.text.strip()
            if text:
                text_parts.append(text)

        for table in document.tables:
            for row in table.rows:
                row_text = " | ".join(
                    cell.text.strip() for cell in row.cells
                    if cell.text.strip()
                )
                if row_text:
                    text_parts.append(row_text)

    except Exception as exc:
        raise ValueError("Invalid or unreadable DOCX file.") from exc

    if not text_parts:
        raise ValueError("No extractable text found in the DOCX file.")

    return [
        {
            "page_number": None,
            "text": "\n".join(text_parts),
        }
    ]
def create_test_docx() -> bytes:
    document = Document()
    document.add_paragraph("Company refund policy")

    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Product"
    table.cell(0, 1).text = "Replacement"

    buffer = BytesIO()
    document.save(buffer)

    return buffer.getvalue()


def test_extract_docx_text():
    docx_bytes = create_test_docx()

    result = extract_docx_text(docx_bytes)

    assert len(result) == 1
    assert result[0]["page_number"] is None
    assert "Company refund policy" in result[0]["text"]
    assert "Product | Replacement" in result[0]["text"]


def test_extract_empty_docx():
    try:
        extract_docx_text(b"")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "empty" in str(exc).lower()

def test_extract_txt_text():
    file_bytes = "Company refund policy".encode("utf-8")

    result = extract_txt_text(file_bytes)

    assert len(result) == 1
    assert result[0]["page_number"] is None
    assert result[0]["text"] == "Company refund policy"


def test_extract_empty_txt():
    try:
        extract_txt_text(b"")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "empty" in str(exc).lower()


def test_extract_invalid_txt_encoding():
    try:
        extract_txt_text(b"\xff\xfe\xfa")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "UTF-8" in str(exc)

def test_extract_document_text_with_txt():
    result = extract_document_text(
        b"Customer refund policy",
        "text/plain",
    )

    assert result[0]["text"] == "Customer refund policy"


def test_extract_document_text_unsupported_type():
    try:
        extract_document_text(b"test", "image/png")
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "Unsupported document content type" in str(exc)

def test_pdf_extraction_to_chunking():
    pdf_bytes = create_test_pdf()

    extracted_pages = extract_pdf_text(pdf_bytes)

    chunks = chunk_document(
        pages=extracted_pages,
        document_id="integration_doc",
        filename="company_policy.pdf",
        chunk_size=800,
        chunk_overlap=120,
    )

    assert len(chunks) == 2

    assert chunks[0]["document_id"] == "integration_doc"
    assert chunks[0]["filename"] == "company_policy.pdf"

    assert chunks[0]["page_number"] == 1
    assert chunks[1]["page_number"] == 2

    assert "Company refund policy" in chunks[0]["text"]
    assert "Product replacement policy" in chunks[1]["text"]