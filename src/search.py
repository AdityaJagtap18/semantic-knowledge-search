"""Semantic search module backed by Sentence-Transformers and pgvector."""

import html
import re
import time
from dataclasses import dataclass
from typing import List, Optional

from src.config import Settings, get_settings
from src.database import search_similar_chunks
from src.embedder import LocalEmbedder


@dataclass
class SearchResult:
    """A single ranked retrieval result."""

    rank: int
    document_name: str
    page_number: Optional[int]
    chunk_index: int
    chunk_text: str
    similarity_score: float


@dataclass
class SearchResponse:
    """Complete search response with timing metadata."""

    query: str
    top_k: int
    document_filter: Optional[str]
    duration_ms: float
    results: List[SearchResult]


_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "does", "for",
    "from", "how", "i", "in", "is", "it", "of", "on", "or", "that", "the",
    "to", "was", "what", "when", "where", "which", "who", "why", "with",
}


def highlight_query_terms(text: str, query: str) -> str:
    """Return HTML-escaped text with <mark> tags around matching query terms.

    Does not mutate the original stored passage.
    """
    escaped = html.escape(text)
    tokens = [
        t for t in re.findall(r"[A-Za-z0-9_]+", query)
        if len(t) >= 2 and t.lower() not in _STOPWORDS
    ]
    if not tokens:
        return escaped

    unique_tokens = sorted(set(tokens), key=len, reverse=True)
    pattern = re.compile(
        r"\b(" + "|".join(re.escape(tok) for tok in unique_tokens) + r")\b",
        flags=re.IGNORECASE,
    )
    return pattern.sub(r"<mark>\1</mark>", escaped)


class SemanticSearchEngine:
    """Performs vector similarity search over indexed document chunks."""

    def __init__(
        self,
        embedder: Optional[LocalEmbedder] = None,
        settings: Optional[Settings] = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embedder = embedder or LocalEmbedder(model_name=self.settings.embedding_model)

    def search(
        self,
        query: str,
        top_k: int = 5,
        document_filter: Optional[str] = None,
    ) -> SearchResponse:
        """Embed query and retrieve top-K most similar chunks from PostgreSQL."""
        cleaned_query = query.strip()
        if not cleaned_query:
            raise ValueError("Search query cannot be empty.")

        start = time.perf_counter()
        query_vec = self.embedder.embed_query(cleaned_query)
        rows = search_similar_chunks(
            query_embedding=query_vec,
            top_k=top_k,
            document_name=document_filter,
            settings=self.settings,
        )
        elapsed_ms = (time.perf_counter() - start) * 1000.0

        results = [
            SearchResult(
                rank=idx,
                document_name=row["document_name"],
                page_number=row.get("page_number"),
                chunk_index=row["chunk_index"],
                chunk_text=row["chunk_text"],
                similarity_score=float(row["similarity"]),
            )
            for idx, row in enumerate(rows, start=1)
        ]

        return SearchResponse(
            query=cleaned_query,
            top_k=top_k,
            document_filter=document_filter,
            duration_ms=round(elapsed_ms, 2),
            results=results,
        )
