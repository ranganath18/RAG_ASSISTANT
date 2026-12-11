from unittest.mock import patch

import pytest

from app.services.retrieval_service import retrieve_relevant_chunks


def test_empty_corpus_returns_empty_status():
    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=[],
    ), patch(
        "app.services.retrieval_service.embed_query"
    ) as mock_embed:
        result = retrieve_relevant_chunks("What is the leave policy?")

    assert result["status"] == "empty_corpus"
    assert result["results"] == []
    mock_embed.assert_not_called()


def test_only_indexed_documents_are_searched():
    documents = [
        {
            "document_id": "doc-1",
            "filename": "policy.pdf",
            "status": "indexed",
        },
        {
            "document_id": "doc-2",
            "filename": "draft.pdf",
            "status": "pending",
        },
        {
            "document_id": "doc-3",
            "filename": "failed.pdf",
            "status": "failed",
        },
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=[],
    ) as mock_search:
        result = retrieve_relevant_chunks("What is the leave policy?")

    assert result["status"] == "no_matches"
    mock_search.assert_called_once_with(
        query_embedding=[0.1, 0.2],
        limit=4,
        document_ids=["doc-1"],
    )


def test_retrieval_returns_source_metadata_and_score():
    documents = [
        {
            "document_id": "doc-1",
            "filename": "employee_policy.pdf",
            "status": "indexed",
        }
    ]

    matches = [
        {
            "chunk_id": "doc-1_1",
            "document_id": "doc-1",
            "chunk_index": 0,
            "page_number": 2,
            "text": "Employees receive 20 days of annual leave.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.91,
        }
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=matches,
    ):
        result = retrieve_relevant_chunks("How many annual leave days?")

    assert result["status"] == "success"
    assert result["results"] == [
        {
            "chunk_id": "doc-1_1",
            "document_id": "doc-1",
            "filename": "employee_policy.pdf",
            "chunk_index": 0,
            "page_number": 2,
            "text": "Employees receive 20 days of annual leave.",
            "score": 0.91,
            "model_name": "BAAI/bge-small-en-v1.5",
        }
    ]


def test_top_k_is_passed_to_vector_search():
    documents = [
        {
            "document_id": "doc-1",
            "filename": "policy.pdf",
            "status": "indexed",
        }
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=[],
    ) as mock_search:
        retrieve_relevant_chunks("What is the policy?", top_k=2)

    assert mock_search.call_args.kwargs["limit"] == 2


@pytest.mark.parametrize("question", ["", "   ", None])
def test_invalid_question_is_rejected(question):
    with pytest.raises(ValueError, match="Question must not be empty"):
        retrieve_relevant_chunks(question)


@pytest.mark.parametrize("top_k", [0, -1, 1.5, True])
def test_invalid_top_k_is_rejected(top_k):
    with pytest.raises(ValueError, match="top_k must be a positive integer"):
        retrieve_relevant_chunks("What is the policy?", top_k=top_k)
from unittest.mock import patch

from app.services.retrieval_service import retrieve_relevant_chunks


def test_similarity_threshold_filters_low_scoring_results():
    documents = [
        {
            "document_id": "doc-1",
            "filename": "policy.pdf",
            "status": "indexed",
        }
    ]

    matches = [
        {
            "chunk_id": "doc-1_1",
            "document_id": "doc-1",
            "chunk_index": 0,
            "page_number": 1,
            "text": "Relevant evidence.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.85,
        },
        {
            "chunk_id": "doc-1_2",
            "document_id": "doc-1",
            "chunk_index": 1,
            "page_number": 2,
            "text": "Low-scoring evidence.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.35,
        },
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=matches,
    ):
        result = retrieve_relevant_chunks(
            "What is the policy?",
            similarity_threshold=0.70,
        )

    assert result["status"] == "success"
    assert len(result["results"]) == 1
    assert result["results"][0]["chunk_id"] == "doc-1_1"


def test_threshold_excluding_all_results_returns_no_matches():
    documents = [
        {
            "document_id": "doc-1",
            "filename": "policy.pdf",
            "status": "indexed",
        }
    ]

    matches = [
        {
            "chunk_id": "doc-1_1",
            "document_id": "doc-1",
            "chunk_index": 0,
            "page_number": 1,
            "text": "Some evidence.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.35,
        }
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=matches,
    ):
        result = retrieve_relevant_chunks(
            "An unrelated question?",
            similarity_threshold=0.70,
        )

    assert result["status"] == "no_matches"
    assert result["results"] == []
from unittest.mock import patch

from app.services.retrieval_service import retrieve_relevant_chunks


def test_deleted_document_chunks_are_excluded():
    documents = [
        {
            "document_id": "active-doc",
            "filename": "active.pdf",
            "status": "indexed",
        }
    ]

    matches = [
        {
            "chunk_id": "active-doc_1",
            "document_id": "active-doc",
            "chunk_index": 0,
            "page_number": 1,
            "text": "Current indexed evidence.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.85,
        },
        {
            "chunk_id": "deleted-doc_1",
            "document_id": "deleted-doc",
            "chunk_index": 0,
            "page_number": 1,
            "text": "Evidence from a deleted document.",
            "model_name": "BAAI/bge-small-en-v1.5",
            "similarity": 0.90,
        },
    ]

    with patch(
        "app.services.retrieval_service.list_knowledge_documents",
        return_value=documents,
    ), patch(
        "app.services.retrieval_service.embed_query",
        return_value=[0.1, 0.2],
    ), patch(
        "app.services.retrieval_service.search_vectors",
        return_value=matches,
    ) as mock_search:
        result = retrieve_relevant_chunks("Find relevant evidence.")

    assert mock_search.call_args.kwargs["document_ids"] == ["active-doc"]
    assert result["status"] == "success"
    assert all(
        item["document_id"] != "deleted-doc"
        for item in result["results"]
    )
