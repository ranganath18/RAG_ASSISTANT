
import math
import os
import uuid

import psycopg
import pytest

from app.config import EMBEDDING_DIMENSION, VECTOR_DATABASE_URL
from app.services.embedding_service import embed_documents, embed_query
from app.services.vector_store_service import (
    delete_document_vectors,
    insert_vectors,
    search_vectors,
)


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_RAG_INTEGRATION_TESTS") != "1",
    reason="Set RUN_RAG_INTEGRATION_TESTS=1 to run real-model integration tests.",
)


def test_real_embedding_and_postgres_vector_lifecycle():
    """Verify real model embeddings and PostgreSQL vector operations."""
    if not VECTOR_DATABASE_URL:
        pytest.fail("VECTOR_DATABASE_URL is not configured.")

    with psycopg.connect(VECTOR_DATABASE_URL) as conn:
        database_name = conn.execute(
            "SELECT current_database()"
        ).fetchone()[0]

    if database_name != "rag_assistant_test":
        pytest.fail(
            "Integration tests must use rag_assistant_test. "
            f"Connected database: {database_name}"
        )

    document_id = f"rag_integration_{uuid.uuid4().hex}"

    text = (
        "RAG retrieves relevant document chunks using "
        "semantic vector similarity."
    )

    try:
        embeddings = embed_documents([text])
        query_embedding = embed_query(
            "How does RAG retrieve relevant documents?"
        )

        assert len(embeddings) == 1
        assert len(embeddings[0]) == EMBEDDING_DIMENSION
        assert len(query_embedding) == EMBEDDING_DIMENSION
        assert all(math.isfinite(value) for value in embeddings[0])
        assert all(math.isfinite(value) for value in query_embedding)

        chunk = {
            "chunk_id": f"{document_id}_1",
            "document_id": document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": text,
        }

        insert_vectors([chunk], embeddings)

        results = search_vectors(query_embedding, limit=5)

        matching_results = [
            result
            for result in results
            if result["document_id"] == document_id
        ]

        assert len(matching_results) == 1
        assert matching_results[0]["text"] == text
        assert matching_results[0]["model_name"]

    finally:
        deleted = delete_document_vectors(document_id)
        assert deleted in (0, 1)
