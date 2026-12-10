
import pytest
from pydantic import ValidationError

from app.schemas.rag import DocumentUploadResult, SourceReference


def test_document_upload_result_accepts_valid_pdf():
    result = DocumentUploadResult(
        document_id="doc-001",
        filename="policy.pdf",
        content_type="application/pdf",
        status="ready",
        page_count=5,
        chunk_count=12,
    )

    assert result.document_id == "doc-001"
    assert result.chunk_count == 12
    assert result.status == "ready"


def test_document_upload_result_rejects_invalid_content_type():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.exe",
            content_type="application/octet-stream",
            status="ready",
            chunk_count=5,
        )


def test_document_upload_result_rejects_negative_chunk_count():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.pdf",
            content_type="application/pdf",
            status="ready",
            chunk_count=-1,
        )


def test_source_reference_accepts_valid_data():
    source = SourceReference(
        document_id="doc-001",
        filename="policy.pdf",
        chunk_id="chunk-001",
        page_number=2,
        excerpt="Returns are accepted within 30 days.",
    )

    assert source.filename == "policy.pdf"
    assert source.page_number == 2


def test_source_reference_rejects_empty_excerpt():
    with pytest.raises(ValidationError):
        SourceReference(
            document_id="doc-001",
            filename="policy.pdf",
            chunk_id="chunk-001",
            excerpt="",
        )
