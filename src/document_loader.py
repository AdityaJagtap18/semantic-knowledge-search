"""Document loading and text extraction for PDF, TXT, and Markdown files."""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF


SUPPORTED_EXTENSIONS = {".pdf", ".txt", ".md", ".markdown"}


@dataclass
class PageContent:
    """Extracted text for a single page (or logical section)."""

    page_number: int
    text: str


@dataclass
class LoadedDocument:
    """Normalized representation of an ingested document."""

    document_name: str
    file_type: str
    file_hash: str
    num_pages: int
    pages: List[PageContent]
    source_url: Optional[str] = None


def compute_sha256(data: bytes) -> str:
    """Compute SHA-256 hex digest for duplicate detection."""
    return hashlib.sha256(data).hexdigest()


def extract_pdf_pages(data: bytes) -> List[PageContent]:
    """Extract text page-by-page from PDF bytes using PyMuPDF."""
    pages: List[PageContent] = []
    with fitz.open(stream=data, filetype="pdf") as pdf:
        for idx, page in enumerate(pdf):
            text = page.get_text("text").strip()
            if text:
                pages.append(PageContent(page_number=idx + 1, text=text))
    return pages


def extract_text_pages(data: bytes) -> List[PageContent]:
    """Decode plain text or Markdown bytes into a single-page PageContent list."""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="replace")
    text = text.strip()
    if not text:
        return []
    return [PageContent(page_number=1, text=text)]


def load_document_from_bytes(
    data: bytes,
    filename: str,
    source_url: Optional[str] = None,
) -> LoadedDocument:
    """Load and extract text from raw file bytes."""
    path = Path(filename)
    ext = path.suffix.lower()
    if ext not in SUPPORTED_EXTENSIONS:
        raise ValueError(
            f"Unsupported file type '{ext}'. Supported: {sorted(SUPPORTED_EXTENSIONS)}"
        )

    file_hash = compute_sha256(data)
    if ext == ".pdf":
        with fitz.open(stream=data, filetype="pdf") as pdf:
            total_pages = len(pdf)
        pages = extract_pdf_pages(data)
        file_type = "pdf"
    else:
        pages = extract_text_pages(data)
        total_pages = 1
        file_type = "markdown" if ext in {".md", ".markdown"} else "txt"

    return LoadedDocument(
        document_name=path.name,
        file_type=file_type,
        file_hash=file_hash,
        num_pages=total_pages,
        pages=pages,
        source_url=source_url,
    )


def load_document_from_path(
    file_path: Path | str,
    source_url: Optional[str] = None,
) -> LoadedDocument:
    """Load and extract text from a local file path."""
    path = Path(file_path)
    if not path.is_file():
        raise FileNotFoundError(f"Document not found: {path}")
    data = path.read_bytes()
    return load_document_from_bytes(data=data, filename=path.name, source_url=source_url)
