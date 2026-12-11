
from app.services.document_chunking_service import chunk_document


def test_chunk_document_preserves_metadata():
    pages = [
        {
            "page_number": 1,
            "text": "A" * 1000,
        }
    ]

    result = chunk_document(
        pages=pages,
        document_id="doc123",
        filename="refund_policy.pdf",
    )

    assert len(result) == 2
    assert result[0]["document_id"] == "doc123"
    assert result[0]["filename"] == "refund_policy.pdf"
    assert result[0]["page_number"] == 1
    assert result[0]["chunk_id"] == "doc123_1"


def test_chunk_document_overlap():
    pages = [
        {
            "page_number": 1,
            "text": "A" * 1000,
        }
    ]

    result = chunk_document(
        pages=pages,
        document_id="doc123",
        filename="policy.txt",
        chunk_size=800,
        chunk_overlap=120,
    )

    assert result[0]["text"][-120:] == result[1]["text"][:120]


def test_chunk_document_keeps_pages_separate():
    pages = [
        {"page_number": 1, "text": "First page content"},
        {"page_number": 2, "text": "Second page content"},
    ]

    result = chunk_document(
        pages=pages,
        document_id="doc123",
        filename="policy.pdf",
    )

    assert len(result) == 2
    assert result[0]["page_number"] == 1
    assert result[1]["page_number"] == 2


def test_chunk_document_rejects_invalid_overlap():
    try:
        chunk_document(
            pages=[],
            document_id="doc123",
            filename="policy.txt",
            chunk_size=100,
            chunk_overlap=100,
        )
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "overlap" in str(exc).lower()


def test_chunk_document_skips_empty_pages():
    pages = [
        {"page_number": 1, "text": ""},
        {"page_number": 2, "text": "Valid policy content"},
    ]

    result = chunk_document(
        pages=pages,
        document_id="doc123",
        filename="policy.pdf",
    )

    assert len(result) == 1
    assert result[0]["page_number"] == 2


def test_short_document_creates_one_chunk():
    pages = [
        {"page_number": 1, "text": "Short refund policy"}
    ]

    result = chunk_document(
        pages=pages,
        document_id="doc123",
        filename="policy.txt",
    )

    assert len(result) == 1
    assert result[0]["text"] == "Short refund policy"


def test_chunk_document_rejects_zero_chunk_size():
    try:
        chunk_document(
            pages=[],
            document_id="doc123",
            filename="policy.txt",
            chunk_size=0,
        )
        assert False, "Expected ValueError"
    except ValueError as exc:
        assert "chunk size" in str(exc).lower()
