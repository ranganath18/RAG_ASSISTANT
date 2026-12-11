
from functools import lru_cache

import numpy as np
from sentence_transformers import SentenceTransformer

from app.config import EMBEDDING_DIMENSION, EMBEDDING_MODEL_NAME
QUERY_INSTRUCTION = (
    "Represent this sentence for searching relevant passages: "
)

@lru_cache(maxsize=1)
def _load_model(model_name: str) -> SentenceTransformer:
    """Load and cache the embedding model once per backend process."""
    try:
        return SentenceTransformer(model_name)
    except Exception as exc:
        raise RuntimeError(
            f"Failed to load embedding model '{model_name}': {exc}"
        ) from exc


def get_embedding_model() -> SentenceTransformer:
    """Return the cached embedding model."""
    return _load_model(EMBEDDING_MODEL_NAME)


def embed_documents(texts: list[str]) -> list[list[float]]:
    """Generate embeddings for a batch of document chunks."""
    if not texts:
        return []

    for index, text in enumerate(texts):
        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                f"Document text at index {index} must not be empty."
            )

    model = get_embedding_model()

    try:
        embeddings = model.encode(
            texts,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
    except Exception as exc:
        raise RuntimeError(
            f"Failed to generate document embeddings: {exc}"
        ) from exc

    embeddings = np.asarray(embeddings)

    if embeddings.shape != (len(texts), EMBEDDING_DIMENSION):
        raise ValueError(
            f"Expected embedding shape "
            f"({len(texts)}, {EMBEDDING_DIMENSION}), "
            f"received {embeddings.shape}."
        )

    if not np.isfinite(embeddings).all():
        raise ValueError("Generated embeddings contain non-finite values.")

    return embeddings.astype(float).tolist()


def embed_query(text: str) -> list[float]:
    """Generate an embedding for a search query using the BGE query instruction."""
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Query text must not be empty.")

    instructed_query = QUERY_INSTRUCTION + text.strip()

    return embed_documents([instructed_query])[0]
