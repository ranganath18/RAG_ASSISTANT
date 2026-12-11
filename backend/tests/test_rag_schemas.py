
import pytest
from pydantic import ValidationError

from app.schemas.rag import DocumentUploadResult, SourceReference


def test_document_upload_result_accepts_valid_pdf():
    result = DocumentUploadResult(
        document_id="doc-001",
        filename="policy.pdf",
        content_type="application/pdf",
        status="indexed",
        page_count=5,
        chunk_count=12,
    )

    assert result.document_id == "doc-001"
    assert result.chunk_count == 12
    assert result.status == "indexed"


@pytest.mark.parametrize(
    "status",
    ["pending", "processing", "indexed", "failed"],
)
def test_document_upload_result_accepts_all_lifecycle_statuses(status):
    result = DocumentUploadResult(
        document_id="doc-001",
        filename="policy.pdf",
        content_type="application/pdf",
        status=status,
    )

    assert result.status == status


def test_document_upload_result_rejects_invalid_status():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.pdf",
            content_type="application/pdf",
            status="ready",
        )


def test_document_upload_result_rejects_invalid_content_type():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.exe",
            content_type="application/octet-stream",
            status="pending",
        )


def test_document_upload_result_rejects_negative_chunk_count():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.pdf",
            content_type="application/pdf",
            status="pending",
            chunk_count=-1,
        )


def test_document_upload_result_rejects_extra_fields():
    with pytest.raises(ValidationError):
        DocumentUploadResult(
            document_id="doc-001",
            filename="policy.pdf",
            content_type="application/pdf",
            status="pending",
            unexpected_field="value",
        )


def test_source_reference_accepts_valid_data():
    source = SourceReference(
        source_id="source-001",
        document_id="doc-001",
        filename="policy.pdf",
        page_number=2,
        chunk_id="chunk-001",
        excerpt="Returns are accepted within 30 days.",
        score=0.87,
    )

    assert source.source_id == "source-001"
    assert source.filename == "policy.pdf"
    assert source.page_number == 2
    assert source.score == 0.87


def test_source_reference_accepts_missing_page_number():
    source = SourceReference(
        source_id="source-001",
        document_id="doc-001",
        filename="policy.txt",
        chunk_id="chunk-001",
        excerpt="Returns are accepted within 30 days.",
        score=0.87,
    )

    assert source.page_number is None


def test_source_reference_rejects_empty_excerpt():
    with pytest.raises(ValidationError):
        SourceReference(
            source_id="source-001",
            document_id="doc-001",
            filename="policy.pdf",
            chunk_id="chunk-001",
            excerpt="",
            score=0.87,
        )


def test_source_reference_rejects_missing_required_score():
    with pytest.raises(ValidationError):
        SourceReference(
            source_id="source-001",
            document_id="doc-001",
            filename="policy.pdf",
            chunk_id="chunk-001",
            excerpt="Returns are accepted within 30 days.",
        )


def test_source_reference_rejects_extra_fields():
    with pytest.raises(ValidationError):
        SourceReference(
            source_id="source-001",
            document_id="doc-001",
            filename="policy.pdf",
            chunk_id="chunk-001",
            excerpt="Returns are accepted within 30 days.",
            score=0.87,
            unexpected_field="value",
        )
