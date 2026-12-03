"""Retrieval evaluation module calculating Recall@5, Recall@10, MRR, and latency."""

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any, Dict, List, Optional

from src.config import Settings, get_settings
from src.search import SemanticSearchEngine


@dataclass
class QueryEvalResult:
    """Evaluation outcome for a single test query."""

    query_id: str
    query: str
    expected_documents: List[str]
    retrieved_documents: List[str]
    top_1_score: float
    hit_at_5: bool
    hit_at_10: bool
    reciprocal_rank: float
    latency_ms: float


@dataclass
class EvaluationSummary:
    """Aggregate retrieval evaluation metrics."""

    total_queries: int
    recall_at_5: float
    recall_at_10: float
    mrr: float
    avg_latency_ms: float
    results: List[QueryEvalResult]


def load_evaluation_queries(path: Optional[Path] = None) -> List[Dict[str, Any]]:
    """Load manually labeled evaluation queries from JSON."""
    cfg = get_settings()
    target = path or cfg.evaluation_file
    with target.open("r", encoding="utf-8") as f:
        data = json.load(f)
    return data


def compute_metrics_from_rankings(
    expected_docs: List[str],
    retrieved_docs: List[str],
) -> Dict[str, Any]:
    """Compute hit@5, hit@10, and reciprocal rank for a single ranked list."""
    expected_set = {d.lower() for d in expected_docs}
    first_relevant_rank: Optional[int] = None

    for idx, doc_name in enumerate(retrieved_docs, start=1):
        if doc_name.lower() in expected_set:
            first_relevant_rank = idx
            break

    hit_5 = first_relevant_rank is not None and first_relevant_rank <= 5
    hit_10 = first_relevant_rank is not None and first_relevant_rank <= 10
    rr = (1.0 / first_relevant_rank) if first_relevant_rank is not None else 0.0
    return {
        "hit_at_5": hit_5,
        "hit_at_10": hit_10,
        "reciprocal_rank": rr,
    }


def run_evaluation(
    engine: Optional[SemanticSearchEngine] = None,
    queries_path: Optional[Path] = None,
    save_report: bool = True,
    settings: Optional[Settings] = None,
) -> EvaluationSummary:
    """Execute all evaluation queries against PostgreSQL + pgvector and compute metrics."""
    cfg = settings or get_settings()
    search_engine = engine or SemanticSearchEngine(settings=cfg)
    queries = load_evaluation_queries(queries_path or cfg.evaluation_file)

    eval_results: List[QueryEvalResult] = []
    for item in queries:
        response = search_engine.search(query=item["query"], top_k=10)
        retrieved_docs = [r.document_name for r in response.results]
        metrics = compute_metrics_from_rankings(
            expected_docs=item["expected_documents"],
            retrieved_docs=retrieved_docs,
        )
        top_1_score = response.results[0].similarity_score if response.results else 0.0
        eval_results.append(
            QueryEvalResult(
                query_id=str(item.get("id", "")),
                query=item["query"],
                expected_documents=item["expected_documents"],
                retrieved_documents=retrieved_docs,
                top_1_score=round(top_1_score, 4),
                hit_at_5=metrics["hit_at_5"],
                hit_at_10=metrics["hit_at_10"],
                reciprocal_rank=round(metrics["reciprocal_rank"], 4),
                latency_ms=response.duration_ms,
            )
        )

    n = len(eval_results)
    recall_5 = sum(1 for r in eval_results if r.hit_at_5) / n if n else 0.0
    recall_10 = sum(1 for r in eval_results if r.hit_at_10) / n if n else 0.0
    mrr = sum(r.reciprocal_rank for r in eval_results) / n if n else 0.0
    avg_latency = sum(r.latency_ms for r in eval_results) / n if n else 0.0

    summary = EvaluationSummary(
        total_queries=n,
        recall_at_5=round(recall_5, 4),
        recall_at_10=round(recall_10, 4),
        mrr=round(mrr, 4),
        avg_latency_ms=round(avg_latency, 2),
        results=eval_results,
    )

    if save_report:
        save_evaluation_report(summary, cfg.outputs_dir)

    return summary


def save_evaluation_report(summary: EvaluationSummary, outputs_dir: Path) -> None:
    """Write JSON and Markdown evaluation reports to outputs/."""
    outputs_dir.mkdir(parents=True, exist_ok=True)
    json_path = outputs_dir / "evaluation_report.json"
    md_path = outputs_dir / "evaluation_report.md"

    payload = {
        "total_queries": summary.total_queries,
        "recall_at_5": summary.recall_at_5,
        "recall_at_10": summary.recall_at_10,
        "mrr": summary.mrr,
        "avg_latency_ms": summary.avg_latency_ms,
        "note": "Relevance labels were manually prepared for this demonstration dataset.",
        "results": [asdict(r) for r in summary.results],
    }
    json_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    lines = [
        "# Semantic Knowledge Search — Evaluation Report",
        "",
        "> **Note:** Relevance labels are manually prepared for this small demonstration dataset.",
        "",
        "## Summary Metrics",
        "",
        f"- **Total Queries:** {summary.total_queries}",
        f"- **Recall@5:** {summary.recall_at_5:.4f}",
        f"- **Recall@10:** {summary.recall_at_10:.4f}",
        f"- **Mean Reciprocal Rank (MRR):** {summary.mrr:.4f}",
        f"- **Average Search Latency:** {summary.avg_latency_ms:.2f} ms",
        "",
        "## Per-Query Results",
        "",
        "| ID | Query | Expected | Top-1 Retrieved | Hit@5 | Hit@10 | RR | Latency (ms) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for r in summary.results:
        top1 = r.retrieved_documents[0] if r.retrieved_documents else "None"
        expected = ", ".join(r.expected_documents)
        lines.append(
            f"| {r.query_id} | {r.query} | {expected} | {top1} | "
            f"{'Yes' if r.hit_at_5 else 'No'} | {'Yes' if r.hit_at_10 else 'No'} | "
            f"{r.reciprocal_rank:.4f} | {r.latency_ms:.2f} |"
        )

    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
