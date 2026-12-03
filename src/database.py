"""PostgreSQL + pgvector database layer using parameterized SQL queries."""

from contextlib import contextmanager
from typing import Any, Dict, Generator, List, Optional, Tuple

import psycopg2
from psycopg2.extras import RealDictCursor, execute_values
from pgvector.psycopg2 import register_vector

from src.config import Settings, get_settings


class DatabaseConnectionError(RuntimeError):
    """Raised when PostgreSQL is unreachable or misconfigured."""


@contextmanager
def get_connection(
    settings: Optional[Settings] = None,
    register_pgvector: bool = True,
) -> Generator[Any, None, None]:
    """Open a PostgreSQL connection with clear error reporting."""
    cfg = settings or get_settings()
    conn = None
    try:
        conn = psycopg2.connect(cfg.dsn, connect_timeout=5)
        if register_pgvector:
            register_vector(conn)
        yield conn
    except psycopg2.OperationalError as exc:
        raise DatabaseConnectionError(
            f"Unable to connect to PostgreSQL at {cfg.pg_host}:{cfg.pg_port}/{cfg.pg_db}. "
            "Ensure PostgreSQL with pgvector is running (e.g., `docker compose up -d`). "
            f"Details: {exc}"
        ) from exc
    finally:
        if conn is not None:
            conn.close()


def check_connection(settings: Optional[Settings] = None) -> Tuple[bool, str]:
    """Verify PostgreSQL connectivity and pgvector availability."""
    cfg = settings or get_settings()
    try:
        with get_connection(cfg, register_pgvector=False) as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT 1;")
                cur.execute(
                    "SELECT EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'vector');"
                )
                has_vector = bool(cur.fetchone()[0])
        if not has_vector:
            return False, "Connected to PostgreSQL, but the 'vector' extension is not enabled."
        return True, f"Connected to {cfg.pg_db} at {cfg.pg_host}:{cfg.pg_port} (pgvector enabled)"
    except DatabaseConnectionError as exc:
        return False, str(exc)
    except psycopg2.Error as exc:
        return False, f"Database check failed: {exc}"


def init_schema(settings: Optional[Settings] = None) -> None:
    """Initialize database extension, tables, and indexes from database/init.sql."""
    cfg = settings or get_settings()
    sql = cfg.init_sql_path.read_text(encoding="utf-8")
    with get_connection(cfg, register_pgvector=False) as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def get_document_by_hash(
    file_hash: str, settings: Optional[Settings] = None
) -> Optional[Dict[str, Any]]:
    """Return document metadata matching a SHA-256 hash, if any."""
    with get_connection(settings) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, document_name, source_url, file_type, file_hash,
                       num_pages, num_chunks, indexed_at
                FROM documents
                WHERE file_hash = %s;
                """,
                (file_hash,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def get_document_by_id(
    doc_id: int, settings: Optional[Settings] = None
) -> Optional[Dict[str, Any]]:
    """Return document metadata by ID."""
    with get_connection(settings) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, document_name, source_url, file_type, file_hash,
                       num_pages, num_chunks, indexed_at
                FROM documents
                WHERE id = %s;
                """,
                (doc_id,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def get_document_by_name(
    document_name: str, settings: Optional[Settings] = None
) -> Optional[Dict[str, Any]]:
    """Return document metadata by filename."""
    with get_connection(settings) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, document_name, source_url, file_type, file_hash,
                       num_pages, num_chunks, indexed_at
                FROM documents
                WHERE document_name = %s;
                """,
                (document_name,),
            )
            row = cur.fetchone()
            return dict(row) if row else None


def insert_document_with_chunks(
    document_name: str,
    source_url: Optional[str],
    file_type: str,
    file_hash: str,
    num_pages: int,
    chunks: List[Tuple[int, int, str, List[float]]],
    settings: Optional[Settings] = None,
) -> int:
    """Insert a document and its chunk embeddings in a single transaction.

    Args:
        chunks: List of tuples (chunk_index, page_number, chunk_text, embedding).
    Returns:
        The newly created document ID.
    """
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO documents (
                    document_name, source_url, file_type, file_hash, num_pages, num_chunks
                )
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING id;
                """,
                (document_name, source_url, file_type, file_hash, num_pages, len(chunks)),
            )
            doc_id = int(cur.fetchone()[0])

            if chunks:
                rows = [
                    (doc_id, document_name, c_idx, page_num, c_text, emb)
                    for (c_idx, page_num, c_text, emb) in chunks
                ]
                execute_values(
                    cur,
                    """
                    INSERT INTO document_chunks (
                        document_id, document_name, chunk_index, page_number, chunk_text, embedding
                    ) VALUES %s;
                    """,
                    rows,
                )
        conn.commit()
    return doc_id


def list_documents(settings: Optional[Settings] = None) -> List[Dict[str, Any]]:
    """List all indexed documents ordered by most recently indexed."""
    with get_connection(settings) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute(
                """
                SELECT id, document_name, source_url, file_type, file_hash,
                       num_pages, num_chunks, indexed_at
                FROM documents
                ORDER BY indexed_at DESC, id DESC;
                """
            )
            return [dict(r) for r in cur.fetchall()]


def delete_document(doc_id: int, settings: Optional[Settings] = None) -> bool:
    """Delete a document and cascade-delete its chunks."""
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM documents WHERE id = %s;", (doc_id,))
            deleted = cur.rowcount > 0
        conn.commit()
    return deleted


def get_stats(settings: Optional[Settings] = None) -> Dict[str, int]:
    """Return total indexed documents and total indexed chunks."""
    with get_connection(settings) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT COUNT(*) FROM documents;")
            total_docs = int(cur.fetchone()[0])
            cur.execute("SELECT COUNT(*) FROM document_chunks;")
            total_chunks = int(cur.fetchone()[0])
    return {"total_documents": total_docs, "total_chunks": total_chunks}


def search_similar_chunks(
    query_embedding: List[float],
    top_k: int = 5,
    document_name: Optional[str] = None,
    settings: Optional[Settings] = None,
) -> List[Dict[str, Any]]:
    """Retrieve top-K chunks by cosine similarity using pgvector."""
    with get_connection(settings) as conn:
        with conn.cursor(cursor_factory=RealDictCursor) as cur:
            if document_name:
                cur.execute(
                    """
                    SELECT
                        id,
                        document_id,
                        document_name,
                        chunk_index,
                        page_number,
                        chunk_text,
                        1 - (embedding <=> %s::vector) AS similarity
                    FROM document_chunks
                    WHERE document_name = %s
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """,
                    (query_embedding, document_name, query_embedding, top_k),
                )
            else:
                cur.execute(
                    """
                    SELECT
                        id,
                        document_id,
                        document_name,
                        chunk_index,
                        page_number,
                        chunk_text,
                        1 - (embedding <=> %s::vector) AS similarity
                    FROM document_chunks
                    ORDER BY embedding <=> %s::vector
                    LIMIT %s;
                    """,
                    (query_embedding, query_embedding, top_k),
                )
            return [dict(row) for row in cur.fetchall()]
