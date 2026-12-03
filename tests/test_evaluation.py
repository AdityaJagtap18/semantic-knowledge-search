"""Tests for retrieval evaluation metrics and dataset."""

from src.evaluation import compute_metrics_from_rankings, load_evaluation_queries


def test_compute_metrics_rank_1():
    m = compute_metrics_from_rankings(
        expected_docs=["kafka_consumers.md"],
        retrieved_docs=["kafka_consumers.md", "other.md"],
    )
    assert m["hit_at_5"] is True
    assert m["hit_at_10"] is True
    assert m["reciprocal_rank"] == 1.0


def test_compute_metrics_rank_7():
    retrieved = [f"doc_{i}.md" for i in range(1, 7)] + ["target.md"]
    m = compute_metrics_from_rankings(
        expected_docs=["target.md"],
        retrieved_docs=retrieved,
    )
    assert m["hit_at_5"] is False
    assert m["hit_at_10"] is True
    assert abs(m["reciprocal_rank"] - (1.0 / 7.0)) < 1e-6


def test_compute_metrics_miss():
    m = compute_metrics_from_rankings(
        expected_docs=["target.md"],
        retrieved_docs=["a.md", "b.md"],
    )
    assert m["hit_at_5"] is False
    assert m["hit_at_10"] is False
    assert m["reciprocal_rank"] == 0.0


def test_evaluation_queries_dataset_valid():
    queries = load_evaluation_queries()
    assert 15 <= len(queries) <= 25
    for q in queries:
        assert "id" in q
        assert "query" in q and q["query"].strip()
        assert "expected_documents" in q and len(q["expected_documents"]) >= 1
