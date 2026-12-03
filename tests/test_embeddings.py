"""Tests for Sentence-Transformers embedding generation."""

import numpy as np
import pytest

from src.embedder import LocalEmbedder


@pytest.fixture(scope="module")
def embedder() -> LocalEmbedder:
    return LocalEmbedder(model_name="sentence-transformers/all-MiniLM-L6-v2")


def test_embedder_dimension_and_normalization(embedder: LocalEmbedder):
    assert embedder.dimension == 384

    texts = [
        "PostgreSQL MVCC handles concurrent transactions without read locks.",
        "Apache Spark distributes RDD transformations across worker nodes.",
    ]
    vectors = embedder.embed_texts(texts)
    assert len(vectors) == 2
    for vec in vectors:
        assert len(vec) == 384
        norm = np.linalg.norm(vec)
        assert np.isclose(norm, 1.0, atol=1e-4)


def test_embed_query_matches_batch_model(embedder: LocalEmbedder):
    query = "How does PostgreSQL handle transactions?"
    q_vec = embedder.embed_query(query)
    t_vec = embedder.embed_texts([query])[0]
    assert len(q_vec) == 384
    cosine_sim = float(np.dot(q_vec, t_vec))
    assert cosine_sim > 0.999


def test_embed_query_rejects_empty(embedder: LocalEmbedder):
    with pytest.raises(ValueError):
        embedder.embed_query("   ")
