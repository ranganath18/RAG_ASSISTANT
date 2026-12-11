
import math
from typing import Any

import psycopg
from pgvector import Vector
from pgvector.psycopg import register_vector

from app.config import (
    EMBEDDING_DIMENSION,
    EMBEDDING_MODEL_NAME,
    VECTOR_DATABASE_URL,
)


TABLE_NAME = "knowledge_vectors"


def _get_connection():
    """Create a PostgreSQL connection exclusively for vector storage."""
    if not VECTOR_DATABASE_URL:
        raise RuntimeError(
            "VECTOR_DATABASE_URL is not configured. "
            "Vector storage requires a dedicated PostgreSQL database."
        )

    try:
        conn = psycopg.connect(VECTOR_DATABASE_URL)
        register_vector(conn)
        return conn
    except Exception as exc:
        raise RuntimeError(
            f"Failed to connect to the vector PostgreSQL database: {exc}"
        ) from exc


def _validate_embedding(embedding: list[float]) -> None:
    """Validate vector dimension and finite numeric values."""
    if len(embedding) != EMBEDDING_DIMENSION:
        raise ValueError(
            f"Expected embedding dimension {EMBEDDING_DIMENSION}, "
            f"received {len(embedding)}."
        )

    if not all(
        isinstance(value, (int, float))
        and not isinstance(value, bool)
        and math.isfinite(value)
        for value in embedding
    ):
        raise ValueError(
            "Embedding must contain only finite numeric values."
        )


def initialize_vector_store() -> None:
    """Create the vector table in the dedicated PostgreSQL database."""
    with _get_connection() as conn:
        conn.execute(
            f"""
            CREATE TABLE IF NOT EXISTS {TABLE_NAME} (
                chunk_id TEXT PRIMARY KEY,
                document_id TEXT NOT NULL,
                chunk_index INTEGER NOT NULL,
                page_number INTEGER,
                content TEXT NOT NULL,
                embedding VECTOR({EMBEDDING_DIMENSION}) NOT NULL,
                model_name TEXT NOT NULL,
                created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
            )
            """
        )


def insert_vectors(
    chunks: list[dict[str, Any]],
    embeddings: list[list[float]],
) -> None:
    """Insert or update document chunk vectors in one transaction."""
    if len(chunks) != len(embeddings):
        raise ValueError(
            "The number of chunks must match the number of embeddings."
        )

    if not chunks:
        return

    records = []

    for chunk, embedding in zip(chunks, embeddings):
        _validate_embedding(embedding)

        if not chunk.get("chunk_id"):
            raise ValueError("Every chunk must have a chunk_id.")

        if not chunk.get("document_id"):
            raise ValueError("Every chunk must have a document_id.")

        if (
            not isinstance(chunk.get("text"), str)
            or not chunk["text"].strip()
        ):
            raise ValueError(
                "Every chunk must contain non-empty text."
            )

        records.append(
            (
                chunk["chunk_id"],
                chunk["document_id"],
                chunk["chunk_index"],
                chunk.get("page_number"),
                chunk["text"],
                Vector(embedding),
                EMBEDDING_MODEL_NAME,
            )
        )

    with _get_connection() as conn:
        with conn.cursor() as cursor:
            cursor.executemany(
                f"""
                INSERT INTO {TABLE_NAME} (
                    chunk_id,
                    document_id,
                    chunk_index,
                    page_number,
                    content,
                    embedding,
                    model_name
                )
                VALUES (%s, %s, %s, %s, %s, %s, %s)
                ON CONFLICT (chunk_id)
                DO UPDATE SET
                    document_id = EXCLUDED.document_id,
                    chunk_index = EXCLUDED.chunk_index,
                    page_number = EXCLUDED.page_number,
                    content = EXCLUDED.content,
                    embedding = EXCLUDED.embedding,
                    model_name = EXCLUDED.model_name,
                    created_at = NOW()
                """,
                records,
            )


def search_vectors(
    query_embedding: list[float],
    limit: int = 5,
    document_ids: list[str] | None = None,
) -> list[dict[str, Any]]:
    """Find the most similar document chunks using cosine distance."""
    _validate_embedding(query_embedding)

    if limit <= 0:
        raise ValueError(
            "Search limit must be greater than zero."
        )

    if document_ids is not None and not document_ids:
        return []

    with _get_connection() as conn:
        if document_ids is None:
            rows = conn.execute(
                f"""
                SELECT
                    chunk_id,
                    document_id,
                    chunk_index,
                    page_number,
                    content,
                    model_name,
                    1 - (embedding <=> %s) AS similarity
                FROM {TABLE_NAME}
                ORDER BY embedding <=> %s
                LIMIT %s
                """,
                (
                    Vector(query_embedding),
                    Vector(query_embedding),
                    limit,
                ),
            ).fetchall()
        else:
            rows = conn.execute(
                f"""
                SELECT
                    chunk_id,
                    document_id,
                    chunk_index,
                    page_number,
                    content,
                    model_name,
                    1 - (embedding <=> %s) AS similarity
                FROM {TABLE_NAME}
                WHERE document_id = ANY(%s)
                ORDER BY embedding <=> %s
                LIMIT %s
                """,
                (
                    Vector(query_embedding),
                    document_ids,
                    Vector(query_embedding),
                    limit,
                ),
            ).fetchall()

    return [
        {
            "chunk_id": row[0],
            "document_id": row[1],
            "chunk_index": row[2],
            "page_number": row[3],
            "text": row[4],
            "model_name": row[5],
            "similarity": float(row[6]),
        }
        for row in rows
    ]


def delete_document_vectors(document_id: str) -> int:
    """Delete all stored vectors belonging to a document."""
    if not document_id:
        raise ValueError("Document ID is required.")

    with _get_connection() as conn:
        cursor = conn.execute(
            f"""
            DELETE FROM {TABLE_NAME}
            WHERE document_id = %s
            """,
            (document_id,),
        )

        return cursor.rowcount
