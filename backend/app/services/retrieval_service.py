
import logging
import math
from time import perf_counter
from typing import Any

from app.services.database_service import list_knowledge_documents
from app.services.embedding_service import embed_query
from app.services.vector_store_service import search_vectors

logger = logging.getLogger(__name__)

DEFAULT_TOP_K = 4
DEFAULT_SIMILARITY_THRESHOLD = 0.635


def retrieve_relevant_chunks(
    question: str,
    top_k: int = DEFAULT_TOP_K,
    similarity_threshold: float | None = DEFAULT_SIMILARITY_THRESHOLD,
) -> dict[str, Any]:
    """Retrieve relevant chunks from indexed knowledge-base documents."""

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must not be empty.")

    if not isinstance(top_k, int) or isinstance(top_k, bool) or top_k <= 0:
        raise ValueError("top_k must be a positive integer.")

    if similarity_threshold is not None:
        if (
            not isinstance(similarity_threshold, (int, float))
            or isinstance(similarity_threshold, bool)
            or not math.isfinite(similarity_threshold)
        ):
            raise ValueError(
                "similarity_threshold must be a finite number or None."
            )

    start_time = perf_counter()

    documents = list_knowledge_documents()

    indexed_documents = {
        document["document_id"]: document
        for document in documents
        if document["status"] == "indexed"
    }

    if not indexed_documents:
        latency_ms = (perf_counter() - start_time) * 1000

        logger.info(
            "Knowledge retrieval completed: results=0, top_k=%d, "
            "latency_ms=%.2f, scores=[]",
            top_k,
            latency_ms,
        )

        return {
            "status": "empty_corpus",
            "results": [],
            "message": "No indexed documents are available.",
        }

    query_embedding = embed_query(question)

    matches = search_vectors(
        query_embedding=query_embedding,
        limit=top_k,
        document_ids=list(indexed_documents.keys()),
    )

    results = []

    for match in matches:
        if (
            similarity_threshold is not None
            and match["similarity"] < similarity_threshold
        ):
            continue

        document = indexed_documents.get(match["document_id"])

        if document is None:
            continue

        results.append(
            {
                "chunk_id": match["chunk_id"],
                "document_id": match["document_id"],
                "filename": document["filename"],
                "chunk_index": match["chunk_index"],
                "page_number": match["page_number"],
                "text": match["text"],
                "score": match["similarity"],
                "model_name": match["model_name"],
            }
        )

    latency_ms = (perf_counter() - start_time) * 1000

    logger.info(
        "Knowledge retrieval completed: results=%d, top_k=%d, "
        "latency_ms=%.2f, scores=%s",
        len(results),
        top_k,
        latency_ms,
        [round(result["score"], 4) for result in results],
    )

    return {
        "status": "success" if results else "no_matches",
        "results": results,
        "message": None if results else "No matching chunks were found.",
    }
