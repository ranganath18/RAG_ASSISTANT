
import uuid

import psycopg
import pytest

from app.config import (
    EMBEDDING_DIMENSION,
    VECTOR_DATABASE_URL,
)
from app.services.vector_store_service import (
    delete_document_vectors,
    initialize_vector_store,
    insert_vectors,
    search_vectors,
)


@pytest.fixture(scope="module", autouse=True)
def verify_vector_test_database():
    """Ensure vector integration tests use only the dedicated test database."""
    if not VECTOR_DATABASE_URL:
        pytest.fail("VECTOR_DATABASE_URL is not configured.")

    with psycopg.connect(VECTOR_DATABASE_URL) as conn:
        database_name = conn.execute(
            "SELECT current_database()"
        ).fetchone()[0]

    if database_name != "rag_assistant_test":
        pytest.fail(
            "Vector tests must use rag_assistant_test. "
            f"Connected database: {database_name}"
        )

    initialize_vector_store()


@pytest.fixture
def test_document_id():
    """Generate a unique document ID for each test."""
    document_id = f"vector_test_{uuid.uuid4().hex}"

    yield document_id

    delete_document_vectors(document_id)


def create_test_embedding(value):
    """Create a synthetic embedding with the configured dimension."""
    return [float(value)] * EMBEDDING_DIMENSION


def test_insert_and_search_vectors(test_document_id):
    chunks = [
        {
            "chunk_id": f"{test_document_id}_1",
            "document_id": test_document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": "Python is a programming language.",
        },
        {
            "chunk_id": f"{test_document_id}_2",
            "document_id": test_document_id,
            "chunk_index": 1,
            "page_number": 1,
            "text": "PostgreSQL is a relational database.",
        },
    ]

    embeddings = [
        create_test_embedding(0.1),
        create_test_embedding(0.9),
    ]

    insert_vectors(chunks, embeddings)

    results = search_vectors(
        query_embedding=embeddings[0],
        limit=2,
    )

    assert len(results) == 2
    assert results[0]["chunk_id"] == chunks[0]["chunk_id"]
    assert results[0]["text"] == chunks[0]["text"]
    assert results[0]["model_name"]


def test_insert_rejects_dimension_mismatch(test_document_id):
    chunks = [
        {
            "chunk_id": f"{test_document_id}_1",
            "document_id": test_document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": "Test document.",
        }
    ]

    wrong_dimension_embedding = [0.1] * 128

    with pytest.raises(ValueError, match="Expected embedding dimension"):
        insert_vectors(chunks, [wrong_dimension_embedding])


def test_insert_rejects_empty_text(test_document_id):
    chunks = [
        {
            "chunk_id": f"{test_document_id}_1",
            "document_id": test_document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": "   ",
        }
    ]

    with pytest.raises(ValueError, match="non-empty text"):
        insert_vectors(chunks, [create_test_embedding(0.1)])


def test_search_rejects_invalid_dimension():
    wrong_dimension_embedding = [0.1] * 128

    with pytest.raises(ValueError, match="Expected embedding dimension"):
        search_vectors(wrong_dimension_embedding)


def test_delete_document_vectors(test_document_id):
    chunks = [
        {
            "chunk_id": f"{test_document_id}_1",
            "document_id": test_document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": "Document to delete.",
        }
    ]

    insert_vectors(chunks, [create_test_embedding(0.1)])

    deleted_count = delete_document_vectors(test_document_id)

    assert deleted_count == 1

    results = search_vectors(
        query_embedding=create_test_embedding(0.1),
        limit=100,
    )

    assert all(
        result["document_id"] != test_document_id
        for result in results
    )
