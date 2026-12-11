import os
import uuid

import psycopg
import pytest

from app.config import EMBEDDING_DIMENSION, VECTOR_DATABASE_URL
from app.services.embedding_service import embed_documents, embed_query
from app.services.vector_store_service import (
    delete_document_vectors,
    insert_vectors,
)
from app.services import retrieval_service


pytestmark = pytest.mark.skipif(
    os.getenv("RUN_RAG_INTEGRATION_TESTS") != "1",
    reason="Set RUN_RAG_INTEGRATION_TESTS=1 to run real-model integration tests.",
)


def test_real_semantic_retrieval_with_fixed_corpus(monkeypatch):
    """Validate real semantic retrieval against a small fixed corpus."""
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

    document_id = f"rag_retrieval_{uuid.uuid4().hex}"

    corpus = [
        {
            "chunk_id": f"{document_id}_1",
            "document_id": document_id,
            "chunk_index": 0,
            "page_number": 1,
            "text": "Employees receive 20 days of annual leave each year.",
        },
        {
            "chunk_id": f"{document_id}_2",
            "document_id": document_id,
            "chunk_index": 1,
            "page_number": 2,
            "text": "Unused annual leave can be carried forward up to 5 days.",
        },
        {
            "chunk_id": f"{document_id}_3",
            "document_id": document_id,
            "chunk_index": 2,
            "page_number": 3,
            "text": "The company provides health insurance to all full-time employees.",
        },
    ]

    fake_documents = [
        {
            "document_id": document_id,
            "filename": "employee_policy.pdf",
            "status": "indexed",
        }
    ]

    try:
        embeddings = embed_documents(
            [chunk["text"] for chunk in corpus]
        )

        assert len(embeddings) == len(corpus)
        assert all(
            len(embedding) == EMBEDDING_DIMENSION
            for embedding in embeddings
        )

        insert_vectors(corpus, embeddings)

        monkeypatch.setattr(
            retrieval_service,
            "list_knowledge_documents",
            lambda: fake_documents,
        )

        direct_result = retrieval_service.retrieve_relevant_chunks(
            "How many annual leave days do employees receive?",
            top_k=4,
        )

        paraphrase_result = retrieval_service.retrieve_relevant_chunks(
            "What is the yearly vacation allowance for staff?",
            top_k=4,
        )

        multi_page_result = retrieval_service.retrieve_relevant_chunks(
            "How many annual leave days are provided, and how many unused days can be carried forward?",
            top_k=4,
        )

        assert direct_result["status"] == "success"
        assert direct_result["results"][0]["chunk_id"] == corpus[0]["chunk_id"]

        assert paraphrase_result["status"] == "success"
        assert corpus[0]["chunk_id"] in [
            item["chunk_id"] for item in paraphrase_result["results"]
        ]

        assert multi_page_result["status"] == "success"
        multi_page_chunk_ids = [
            item["chunk_id"] for item in multi_page_result["results"]
        ]
        assert corpus[0]["chunk_id"] in multi_page_chunk_ids
        assert corpus[1]["chunk_id"] in multi_page_chunk_ids
        
        not_in_corpus_result = retrieval_service.retrieve_relevant_chunks(
            "What is the company's maternity leave policy?",
            top_k=4,
        )

        unrelated_result = retrieval_service.retrieve_relevant_chunks(
            "How do I repair a motorcycle engine?",
            top_k=4,
        )
        positive_result_2 = retrieval_service.retrieve_relevant_chunks(
            "How much paid time off does an employee get annually?",
            top_k=4,
        )

        positive_result_3 = retrieval_service.retrieve_relevant_chunks(
            "Can staff save some of their unused vacation days for the next year?",
            top_k=4,
        )

        negative_result_2 = retrieval_service.retrieve_relevant_chunks(
            "What is the company's remote work policy?",
            top_k=4,
        )

        negative_result_3 = retrieval_service.retrieve_relevant_chunks(
            "Does the company provide performance bonuses?",
            top_k=4,
        )
        assert positive_result_2["status"] == "success"
        assert positive_result_3["status"] == "success"

        assert negative_result_2["status"] == "no_matches"
        assert negative_result_3["status"] == "no_matches"
        assert not_in_corpus_result["status"] == "no_matches"
        assert unrelated_result["status"] == "no_matches"
        print("\nRetrieval score calibration:")
        print("Direct question:", [
            round(item["score"], 4)
            for item in direct_result["results"]
        ])
        print("Paraphrase question:", [
            round(item["score"], 4)
            for item in paraphrase_result["results"]
        ])
        print("Multi-page question:", [
            round(item["score"], 4)
            for item in multi_page_result["results"]
        ])
        print("Not-in-corpus question:", [
            round(item["score"], 4)
            for item in not_in_corpus_result["results"]
        ])
        print("Unrelated question:", [
            round(item["score"], 4)
            for item in unrelated_result["results"]
        ])
        print("Positive paraphrase 2:", [
            round(item["score"], 4)
            for item in positive_result_2["results"]
        ])
        print("Positive paraphrase 3:", [
            round(item["score"], 4)
            for item in positive_result_3["results"]
        ])
        print("Missing evidence 2:", [
            round(item["score"], 4)
            for item in negative_result_2["results"]
        ])
        print("Missing evidence 3:", [
            round(item["score"], 4)
            for item in negative_result_3["results"]
        ])
        
    finally:
        delete_document_vectors(document_id)
