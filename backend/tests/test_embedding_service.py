
import numpy as np
import pytest

from app.services import embedding_service


class MockEmbeddingModel:
    def encode(self, texts, **kwargs):
        return np.ones((len(texts), 384), dtype=float)


def test_embed_documents_returns_finite_vectors(monkeypatch):
    monkeypatch.setattr(
        embedding_service,
        "get_embedding_model",
        lambda: MockEmbeddingModel(),
    )

    embeddings = embedding_service.embed_documents(
        ["First document", "Second document"]
    )

    assert len(embeddings) == 2

    for embedding in embeddings:
        assert len(embedding) == embedding_service.EMBEDDING_DIMENSION
        assert all(np.isfinite(value) for value in embedding)


def test_embed_documents_rejects_empty_text():
    with pytest.raises(ValueError, match="must not be empty"):
        embedding_service.embed_documents(["Valid text", "  "])


def test_embed_query_rejects_empty_text():
    with pytest.raises(ValueError, match="must not be empty"):
        embedding_service.embed_query("")
def test_embed_query_applies_bge_instruction(monkeypatch):
    captured_texts = []

    class MockQueryModel:
        def encode(self, texts, **kwargs):
            captured_texts.extend(texts)
            return np.ones((len(texts), 384), dtype=float)

    monkeypatch.setattr(
        embedding_service,
        "get_embedding_model",
        lambda: MockQueryModel(),
    )

    embedding_service.embed_query("What is the leave policy?")

    assert captured_texts == [
        embedding_service.QUERY_INSTRUCTION
        + "What is the leave policy?"
    ]

def test_embed_documents_rejects_dimension_mismatch(monkeypatch):
    class WrongDimensionModel:
        def encode(self, texts, **kwargs):
            return np.ones((len(texts), 128), dtype=float)

    monkeypatch.setattr(
        embedding_service,
        "get_embedding_model",
        lambda: WrongDimensionModel(),
    )

    with pytest.raises(ValueError, match="Expected embedding shape"):
        embedding_service.embed_documents(["Test document"])


def test_model_load_failure_returns_clear_error(monkeypatch):
    def fail_to_load(model_name):
        raise OSError("Model files unavailable")

    embedding_service._load_model.cache_clear()

    monkeypatch.setattr(
        embedding_service,
        "SentenceTransformer",
        fail_to_load,
    )

    with pytest.raises(RuntimeError, match="Failed to load embedding model"):
        embedding_service.get_embedding_model()

    embedding_service._load_model.cache_clear()


def test_embed_documents_handles_empty_batch():
    assert embedding_service.embed_documents([]) == []
