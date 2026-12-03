"""End-to-end document ingestion pipeline."""

from dataclasses import dataclass
from pathlib import Path
from typing import Callable, List, Optional

from src.chunker import chunk_pages
from src.config import Settings, get_settings
from src.database import (
    delete_document,
    get_document_by_hash,
    get_document_by_name,
    insert_document_with_chunks,
)
from src.document_loader import (
    LoadedDocument,
    SUPPORTED_EXTENSIONS,
    load_document_from_bytes,
    load_document_from_path,
)
from src.embedder import LocalEmbedder


@dataclass
class IngestionResult:
    """Outcome of ingesting a single document."""

    document_name: str
    status: str  # "indexed", "skipped_duplicate", "skipped_empty", "error"
    document_id: Optional[int] = None
    num_pages: int = 0
    num_chunks: int = 0
    message: str = ""


def _ingest_loaded_document(
    doc: LoadedDocument,
    embedder: LocalEmbedder,
    chunk_size: int,
    chunk_overlap: int,
    replace_existing: bool = False,
    settings: Optional[Settings] = None,
) -> IngestionResult:
    """Chunk, embed, and store an already-loaded document."""
    existing_by_hash = get_document_by_hash(doc.file_hash, settings=settings)
    if existing_by_hash and not replace_existing:
        return IngestionResult(
            document_name=doc.document_name,
            status="skipped_duplicate",
            document_id=existing_by_hash["id"],
            num_pages=existing_by_hash["num_pages"],
            num_chunks=existing_by_hash["num_chunks"],
            message=f"Duplicate content detected (matches '{existing_by_hash['document_name']}').",
        )

    if replace_existing:
        if existing_by_hash:
            delete_document(existing_by_hash["id"], settings=settings)
        existing_by_name = get_document_by_name(doc.document_name, settings=settings)
        if existing_by_name:
            delete_document(existing_by_name["id"], settings=settings)

    chunks = chunk_pages(
        doc.pages,
        chunk_size=chunk_size,
        chunk_overlap=chunk_overlap,
    )
    if not chunks:
        return IngestionResult(
            document_name=doc.document_name,
            status="skipped_empty",
            num_pages=doc.num_pages,
            num_chunks=0,
            message="No extractable text found in document.",
        )

    texts = [c.chunk_text for c in chunks]
    embeddings = embedder.embed_texts(texts)

    chunk_rows = [
        (c.chunk_index, c.page_number, c.chunk_text, emb)
        for c, emb in zip(chunks, embeddings)
    ]

    doc_id = insert_document_with_chunks(
        document_name=doc.document_name,
        source_url=doc.source_url,
        file_type=doc.file_type,
        file_hash=doc.file_hash,
        num_pages=doc.num_pages,
        chunks=chunk_rows,
        settings=settings,
    )

    return IngestionResult(
        document_name=doc.document_name,
        status="indexed",
        document_id=doc_id,
        num_pages=doc.num_pages,
        num_chunks=len(chunk_rows),
        message=f"Indexed {len(chunk_rows)} chunks across {doc.num_pages} page(s).",
    )


def ingest_bytes(
    data: bytes,
    filename: str,
    source_url: Optional[str] = None,
    embedder: Optional[LocalEmbedder] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    replace_existing: bool = False,
    settings: Optional[Settings] = None,
) -> IngestionResult:
    """Ingest a document from raw bytes (e.g. Streamlit upload)."""
    cfg = settings or get_settings()
    emb = embedder or LocalEmbedder(model_name=cfg.embedding_model)
    doc = load_document_from_bytes(data=data, filename=filename, source_url=source_url)
    return _ingest_loaded_document(
        doc=doc,
        embedder=emb,
        chunk_size=chunk_size or cfg.chunk_size,
        chunk_overlap=chunk_overlap or cfg.chunk_overlap,
        replace_existing=replace_existing,
        settings=cfg,
    )


def ingest_file(
    file_path: Path | str,
    source_url: Optional[str] = None,
    embedder: Optional[LocalEmbedder] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    replace_existing: bool = False,
    settings: Optional[Settings] = None,
) -> IngestionResult:
    """Ingest a single local file."""
    cfg = settings or get_settings()
    emb = embedder or LocalEmbedder(model_name=cfg.embedding_model)
    doc = load_document_from_path(file_path=file_path, source_url=source_url)
    return _ingest_loaded_document(
        doc=doc,
        embedder=emb,
        chunk_size=chunk_size or cfg.chunk_size,
        chunk_overlap=chunk_overlap or cfg.chunk_overlap,
        replace_existing=replace_existing,
        settings=cfg,
    )


def ingest_directory(
    directory: Optional[Path] = None,
    embedder: Optional[LocalEmbedder] = None,
    chunk_size: Optional[int] = None,
    chunk_overlap: Optional[int] = None,
    replace_existing: bool = False,
    progress_callback: Optional[Callable[[int, int, str], None]] = None,
    settings: Optional[Settings] = None,
) -> List[IngestionResult]:
    """Ingest all supported documents in a directory."""
    cfg = settings or get_settings()
    target_dir = directory or cfg.documents_dir
    if not target_dir.exists():
        return []

    files = sorted(
        p for p in target_dir.iterdir()
        if p.is_file() and p.suffix.lower() in SUPPORTED_EXTENSIONS
    )
    emb = embedder or LocalEmbedder(model_name=cfg.embedding_model)
    results: List[IngestionResult] = []
    total = len(files)

    for idx, file_path in enumerate(files, start=1):
        if progress_callback:
            progress_callback(idx, total, file_path.name)
        try:
            res = ingest_file(
                file_path=file_path,
                embedder=emb,
                chunk_size=chunk_size or cfg.chunk_size,
                chunk_overlap=chunk_overlap or cfg.chunk_overlap,
                replace_existing=replace_existing,
                settings=cfg,
            )
        except Exception as exc:
            res = IngestionResult(
                document_name=file_path.name,
                status="error",
                message=str(exc),
            )
        results.append(res)

    return results
