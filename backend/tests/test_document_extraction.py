
from io import BytesIO
from pathlib import Path

import pymupdf
import pytest
from docx import Document

from app.services.document_extraction_service import (
    DOCX_CONTENT_TYPE,
    validate_document_file,
    extract_pdf_text,
    extract_docx_text,
    extract_txt_text,
    extract_document_text,
)
from app.services.document_chunking_service import chunk_document


# ---------------------------------------------------------
# Test fixtures
# ---------------------------------------------------------

FIXTURES_DIR = Path(__file__).parent / "fixtures"

PDF_FIXTURE = FIXTURES_DIR / "sample_policy.pdf"
DOCX_FIXTURE = FIXTURES_DIR / "sample_policy.docx"
TXT_FIXTURE = FIXTURES_DIR / "sample_policy.txt"


def read_fixture(file_path: Path) -> bytes:
    return file_path.read_bytes()


# ---------------------------------------------------------
# File validation tests
# ---------------------------------------------------------

def test_validate_valid_pdf():
    validate_document_file(
        read_fixture(PDF_FIXTURE),
        "sample_policy.pdf",
        "application/pdf",
    )


def test_validate_valid_docx():
    validate_document_file(
        read_fixture(DOCX_FIXTURE),
        "sample_policy.docx",
        DOCX_CONTENT_TYPE,
    )


def test_validate_valid_txt():
    validate_document_file(
        read_fixture(TXT_FIXTURE),
        "sample_policy.txt",
        "text/plain",
    )


def test_validate_empty_file():
    with pytest.raises(ValueError, match="empty"):
        validate_document_file(
            b"",
            "policy.txt",
            "text/plain",
        )


def test_validate_unsupported_extension():
    with pytest.raises(ValueError, match="Unsupported"):
        validate_document_file(
            b"some content",
            "policy.csv",
            "text/plain",
        )


def test_validate_mismatched_extension_and_content_type():
    with pytest.raises(ValueError, match="do not match"):
        validate_document_file(
            b"some content",
            "policy.pdf",
            "text/plain",
        )


def test_validate_invalid_pdf_content():
    with pytest.raises(ValueError, match="valid PDF"):
        validate_document_file(
            b"This is not a PDF file",
            "policy.pdf",
            "application/pdf",
        )


def test_validate_invalid_docx_content():
    with pytest.raises(ValueError, match="Invalid DOCX"):
        validate_document_file(
            b"This is not a DOCX file",
            "policy.docx",
            DOCX_CONTENT_TYPE,
        )


def test_validate_invalid_txt_encoding():
    with pytest.raises(ValueError, match="UTF-8"):
        validate_document_file(
            b"\xff\xfe\xfa",
            "policy.txt",
            "text/plain",
        )


def test_validate_file_size_limit(monkeypatch):
    monkeypatch.setattr(
        "app.services.document_extraction_service.MAX_FILE_SIZE",
        10,
    )

    with pytest.raises(ValueError, match="100 MB"):
        validate_document_file(
            b"A" * 11,
            "policy.txt",
            "text/plain",
        )


# ---------------------------------------------------------
# PDF extraction tests
# ---------------------------------------------------------

def test_extract_pdf_text():
    result = extract_pdf_text(read_fixture(PDF_FIXTURE))

    assert len(result) == 2

    assert result[0]["page_number"] == 1
    assert "Company Refund Policy" in result[0]["text"]
    assert "30 days" in result[0]["text"]

    assert result[1]["page_number"] == 2
    assert "Product Replacement Policy" in result[1]["text"]
    assert "15 days" in result[1]["text"]


def test_extract_empty_pdf():
    with pytest.raises(ValueError, match="empty"):
        extract_pdf_text(b"")


def test_extract_pdf_without_extractable_text():
    pdf = pymupdf.open()
    pdf.new_page()

    pdf_bytes = pdf.tobytes()
    pdf.close()

    with pytest.raises(ValueError, match="No extractable text"):
        extract_pdf_text(pdf_bytes)


def test_extract_pdf_exceeding_page_limit(monkeypatch):
    monkeypatch.setattr(
        "app.services.document_extraction_service.MAX_PDF_PAGES",
        1,
    )

    with pytest.raises(ValueError, match="100-page limit"):
        extract_pdf_text(read_fixture(PDF_FIXTURE))


# ---------------------------------------------------------
# DOCX extraction tests
# ---------------------------------------------------------

def test_extract_docx_text():
    result = extract_docx_text(read_fixture(DOCX_FIXTURE))

    assert len(result) == 1
    assert result[0]["page_number"] is None

    assert "Company Knowledge Base" in result[0]["text"]
    assert "30 days" in result[0]["text"]
    assert "Product | Replacement" in result[0]["text"]
    assert "15 days" in result[0]["text"]


def test_extract_empty_docx():
    with pytest.raises(ValueError, match="empty"):
        extract_docx_text(b"")


def test_extract_docx_without_text():
    document = Document()
    buffer = BytesIO()
    document.save(buffer)

    with pytest.raises(ValueError, match="No extractable text"):
        extract_docx_text(buffer.getvalue())


# ---------------------------------------------------------
# TXT extraction tests
# ---------------------------------------------------------

def test_extract_txt_text():
    result = extract_txt_text(read_fixture(TXT_FIXTURE))

    assert len(result) == 1
    assert result[0]["page_number"] is None
    assert "Company Refund Policy" in result[0]["text"]
    assert "30 days" in result[0]["text"]
    assert "original receipt" in result[0]["text"]


def test_extract_txt_with_utf8_bom():
    result = extract_txt_text(
        b"\xef\xbb\xbfCompany refund policy"
    )

    assert result[0]["text"] == "Company refund policy"


def test_extract_empty_txt():
    with pytest.raises(ValueError, match="empty"):
        extract_txt_text(b"")


def test_extract_txt_with_only_whitespace():
    with pytest.raises(ValueError, match="No extractable text"):
        extract_txt_text(b"   \n\t  ")


def test_extract_invalid_txt_encoding():
    with pytest.raises(ValueError, match="UTF-8"):
        extract_txt_text(b"\xff\xfe\xfa")


# ---------------------------------------------------------
# Common document extraction interface tests
# ---------------------------------------------------------

def test_extract_document_text_with_pdf():
    result = extract_document_text(
        read_fixture(PDF_FIXTURE),
        "application/pdf",
        "sample_policy.pdf",
    )

    assert len(result) == 2
    assert result[0]["page_number"] == 1
    assert result[1]["page_number"] == 2


def test_extract_document_text_with_docx():
    result = extract_document_text(
        read_fixture(DOCX_FIXTURE),
        DOCX_CONTENT_TYPE,
        "sample_policy.docx",
    )

    assert "Company Knowledge Base" in result[0]["text"]


def test_extract_document_text_with_txt():
    result = extract_document_text(
        read_fixture(TXT_FIXTURE),
        "text/plain",
        "sample_policy.txt",
    )

    assert "Company Refund Policy" in result[0]["text"]


def test_extract_document_text_unsupported_type():
    with pytest.raises(ValueError, match="Unsupported"):
        extract_document_text(
            b"test",
            "image/png",
            "image.png",
        )


# ---------------------------------------------------------
# Extraction + chunking integration test
# ---------------------------------------------------------

def test_pdf_extraction_to_chunking():
    extracted_pages = extract_document_text(
        read_fixture(PDF_FIXTURE),
        "application/pdf",
        "sample_policy.pdf",
    )

    chunks = chunk_document(
        pages=extracted_pages,
        document_id="integration_doc",
        filename="sample_policy.pdf",
        chunk_size=800,
        chunk_overlap=120,
    )

    assert len(chunks) == 2

    assert chunks[0]["document_id"] == "integration_doc"
    assert chunks[0]["filename"] == "sample_policy.pdf"
    assert chunks[0]["page_number"] == 1
    assert "Company Refund Policy" in chunks[0]["text"]

    assert chunks[1]["page_number"] == 2
    assert "Product Replacement Policy" in chunks[1]["text"]

    assert chunks[0]["chunk_index"] == 0
    assert chunks[1]["chunk_index"] == 1
