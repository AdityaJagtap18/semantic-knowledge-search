"""Tests for semantic search engine and query highlighting."""

from unittest.mock import MagicMock, patch

from src.search import SemanticSearchEngine, highlight_query_terms


def test_highlight_query_terms_preserves_original_and_escapes_html():
    original = "Kafka <consumer> groups rebalance partitions when a consumer fails."
    highlighted = highlight_query_terms(original, "How do Kafka consumers rebalance?")

    assert "&lt;consumer&gt;" in highlighted
    assert "<mark>Kafka</mark>" in highlighted
    assert "<mark>rebalance</mark>" in highlighted
    # Original string remains unchanged
    assert "<mark>" not in original


def test_search_engine_returns_ranked_results():
    fake_embedder = MagicMock()
    fake_embedder.embed_query.return_value = [0.1] * 384

    mock_rows = [
        {
            "id": 1,
            "document_id": 10,
            "document_name": "kafka_consumers.md",
            "chunk_index": 2,
            "page_number": 1,
            "chunk_text": "Consumer group rebalancing redistributes partitions.",
            "similarity": 0.875,
        },
        {
            "id": 2,
            "document_id": 11,
            "document_name": "postgresql_transactions.md",
            "chunk_index": 0,
            "page_number": 3,
            "chunk_text": "PostgreSQL uses MVCC for transaction isolation.",
            "similarity": 0.412,
        },
    ]

    with patch("src.search.search_similar_chunks", return_value=mock_rows) as mock_db:
        engine = SemanticSearchEngine(embedder=fake_embedder)
        response = engine.search("Kafka consumer rebalance", top_k=5)

    mock_db.assert_called_once()
    assert response.top_k == 5
    assert len(response.results) == 2
    assert response.results[0].rank == 1
    assert response.results[0].document_name == "kafka_consumers.md"
    assert response.results[0].similarity_score == 0.875
    assert response.results[1].rank == 2
