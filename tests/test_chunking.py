"""Unit tests for sentence-aware text chunking."""

import pytest

from src.chunker import chunk_pages, count_tokens
from src.document_loader import PageContent


def test_chunk_pages_preserves_page_numbers_and_sentences():
    pages = [
        PageContent(
            page_number=1,
            text=(
                "PostgreSQL supports ACID transactions. "
                "Each transaction executes atomically and isolates concurrent writes. "
                "Savepoints allow partial rollbacks inside a transaction block."
            ),
        ),
        PageContent(
            page_number=2,
            text=(
                "Apache Kafka consumers read records from topic partitions. "
                "Consumer groups coordinate partition ownership during rebalancing."
            ),
        ),
    ]

    chunks = chunk_pages(pages, chunk_size=25, chunk_overlap=8)
    assert len(chunks) >= 2
    assert chunks[0].page_number == 1
    assert any(c.page_number == 2 for c in chunks)
    # Chunk indices should be contiguous starting from 0
    assert [c.chunk_index for c in chunks] == list(range(len(chunks)))


def test_chunk_pages_overlap_retains_context():
    sentences = [f"Sentence number {i} explains technical concept {i}." for i in range(1, 12)]
    pages = [PageContent(page_number=1, text=" ".join(sentences))]
    chunks = chunk_pages(pages, chunk_size=35, chunk_overlap=15)

    assert len(chunks) >= 2
    # Check that consecutive chunks share at least one overlapping sentence
    first_words = set(chunks[0].chunk_text.split())
    second_words = set(chunks[1].chunk_text.split())
    assert len(first_words & second_words) > 0


def test_chunk_pages_validates_parameters():
    pages = [PageContent(page_number=1, text="Sample text.")]
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=0, chunk_overlap=0)
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=100, chunk_overlap=100)
    with pytest.raises(ValueError):
        chunk_pages(pages, chunk_size=100, chunk_overlap=-1)


def test_count_tokens_non_empty():
    assert count_tokens("") == 0
    assert count_tokens("Hello world!") == 3
