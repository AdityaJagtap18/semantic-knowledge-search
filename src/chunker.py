"""Sentence-aware text chunking with configurable token size and overlap."""

import re
from dataclasses import dataclass
from typing import List

from src.document_loader import PageContent


@dataclass
class TextChunk:
    """A single chunk of text with provenance metadata."""

    chunk_index: int
    page_number: int
    chunk_text: str
    token_count: int


_TOKEN_PATTERN = re.compile(r"\w+|[^\w\s]")
_SENTENCE_SPLIT_PATTERN = re.compile(r"(?<=[.!?])\s+|\n{2,}")


def count_tokens(text: str) -> int:
    """Estimate token count using word and punctuation segmentation."""
    if not text:
        return 0
    return len(_TOKEN_PATTERN.findall(text))


def _split_into_sentences(text: str) -> List[str]:
    """Split text into sentences/paragraphs without breaking normal sentences."""
    raw_parts = _SENTENCE_SPLIT_PATTERN.split(text.strip())
    sentences: List[str] = []
    for part in raw_parts:
        cleaned = re.sub(r"\s+", " ", part).strip()
        if cleaned:
            sentences.append(cleaned)
    return sentences


def _split_long_sentence(sentence: str, max_tokens: int) -> List[str]:
    """Fallback splitter when a single sentence exceeds max_tokens."""
    words = sentence.split()
    pieces: List[str] = []
    current: List[str] = []
    current_tokens = 0

    for word in words:
        wt = count_tokens(word)
        if current and current_tokens + wt > max_tokens:
            pieces.append(" ".join(current))
            current = [word]
            current_tokens = wt
        else:
            current.append(word)
            current_tokens += wt

    if current:
        pieces.append(" ".join(current))
    return pieces


def chunk_pages(
    pages: List[PageContent],
    chunk_size: int = 500,
    chunk_overlap: int = 75,
) -> List[TextChunk]:
    """Split extracted pages into overlapping, sentence-preserving chunks.

    Args:
        pages: List of PageContent objects with page_number and text.
        chunk_size: Target maximum tokens per chunk.
        chunk_overlap: Target overlap tokens between consecutive chunks.

    Returns:
        Ordered list of TextChunk objects.
    """
    if chunk_size <= 0:
        raise ValueError("chunk_size must be positive")
    if chunk_overlap < 0:
        raise ValueError("chunk_overlap cannot be negative")
    if chunk_overlap >= chunk_size:
        raise ValueError("chunk_overlap must be smaller than chunk_size")

    chunks: List[TextChunk] = []
    chunk_idx = 0

    for page in pages:
        sentences: List[str] = []
        for s in _split_into_sentences(page.text):
            if count_tokens(s) > chunk_size:
                sentences.extend(_split_long_sentence(s, chunk_size))
            else:
                sentences.append(s)

        if not sentences:
            continue

        current_sentences: List[str] = []
        current_tokens = 0

        for sentence in sentences:
            s_tokens = count_tokens(sentence)
            if current_sentences and current_tokens + s_tokens > chunk_size:
                chunk_text = " ".join(current_sentences).strip()
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_idx,
                        page_number=page.page_number,
                        chunk_text=chunk_text,
                        token_count=count_tokens(chunk_text),
                    )
                )
                chunk_idx += 1

                # Retain trailing sentences up to chunk_overlap tokens
                overlap_sentences: List[str] = []
                overlap_tokens = 0
                for prev_s in reversed(current_sentences):
                    pt = count_tokens(prev_s)
                    if overlap_tokens + pt <= chunk_overlap:
                        overlap_sentences.insert(0, prev_s)
                        overlap_tokens += pt
                    else:
                        break

                current_sentences = overlap_sentences + [sentence]
                current_tokens = sum(count_tokens(s) for s in current_sentences)
            else:
                current_sentences.append(sentence)
                current_tokens += s_tokens

        if current_sentences:
            chunk_text = " ".join(current_sentences).strip()
            chunks.append(
                TextChunk(
                    chunk_index=chunk_idx,
                    page_number=page.page_number,
                    chunk_text=chunk_text,
                    token_count=count_tokens(chunk_text),
                )
            )
            chunk_idx += 1

    return chunks
