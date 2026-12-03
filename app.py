"""Streamlit UI for Semantic Knowledge Search."""

from pathlib import Path
from typing import List, Optional

import pandas as pd
import plotly.express as px
import streamlit as st

from src.config import get_settings
from src.database import (
    DatabaseConnectionError,
    check_connection,
    delete_document,
    get_stats,
    init_schema,
    list_documents,
)
from src.embedder import LocalEmbedder
from src.evaluation import EvaluationSummary, load_evaluation_queries, run_evaluation
from src.ingestion import ingest_bytes, ingest_directory, ingest_file
from src.search import SemanticSearchEngine, highlight_query_terms

st.set_page_config(
    page_title="Semantic Knowledge Search",
    page_icon="🔎",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Subtle light-theme card styling
st.markdown(
    """
    <style>
    .result-card {
        background-color: #F8FAFC;
        border: 1px solid #E2E8F0;
        border-radius: 8px;
        padding: 1rem 1.25rem;
        margin-bottom: 0.9rem;
    }
    .result-meta {
        font-size: 0.88rem;
        color: #475569;
        margin-bottom: 0.5rem;
    }
    mark {
        background-color: #FEF08A;
        color: #0F172A;
        padding: 0.05rem 0.2rem;
        border-radius: 3px;
    }
    [data-testid="stMetricValue"] {
        font-size: 1.45rem;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner="Loading embedding model...")
def load_embedder(model_name: str) -> LocalEmbedder:
    """Load and cache the SentenceTransformer embedder once."""
    return LocalEmbedder(model_name=model_name)


def init_session_state() -> None:
    if "search_history" not in st.session_state:
        st.session_state.search_history = []
    if "eval_summary" not in st.session_state:
        st.session_state.eval_summary = None
    if "last_response" not in st.session_state:
        st.session_state.last_response = None


def render_dashboard_overview(
    db_ok: bool,
    db_msg: str,
    model_name: str,
    device_label: str,
) -> None:
    """Section A — Dashboard Overview."""
    st.subheader("Dashboard Overview")
    if db_ok:
        try:
            stats = get_stats()
            total_docs = stats["total_documents"]
            total_chunks = stats["total_chunks"]
        except DatabaseConnectionError as exc:
            total_docs = 0
            total_chunks = 0
            st.error(str(exc))
    else:
        total_docs = 0
        total_chunks = 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total Indexed Documents", total_docs)
    col2.metric("Total Indexed Chunks", total_chunks)
    col3.metric("Embedding Model", model_name.split("/")[-1], help=f"{model_name} ({device_label})")
    col4.metric("Database Status", "Connected" if db_ok else "Disconnected")

    if not db_ok:
        st.error(
            f"**PostgreSQL Connection Error:** {db_msg}\n\n"
            "Start PostgreSQL + pgvector with `docker compose up -d` and click **Retry DB Connection** in the sidebar."
        )


def render_document_management(
    db_ok: bool,
    embedder: LocalEmbedder,
    chunk_size: int,
    chunk_overlap: int,
) -> None:
    """Section B — Document Management."""
    st.header("Document Management")
    cfg = get_settings()

    if not db_ok:
        st.warning("Connect to PostgreSQL + pgvector to upload, index, or manage documents.")
        return

    col_upload, col_corpus = st.columns([3, 2])

    with col_upload:
        uploaded_files = st.file_uploader(
            "Upload technical documents (PDF, TXT, Markdown)",
            type=["pdf", "txt", "md", "markdown"],
            accept_multiple_files=True,
        )
        if st.button("Index Documents", type="primary", disabled=not uploaded_files):
            progress = st.progress(0.0, text="Starting indexing...")
            results = []
            total = len(uploaded_files)
            for idx, uf in enumerate(uploaded_files, start=1):
                progress.progress(idx / total, text=f"Indexing {uf.name} ({idx}/{total})...")
                res = ingest_bytes(
                    data=uf.getvalue(),
                    filename=uf.name,
                    embedder=embedder,
                    chunk_size=chunk_size,
                    chunk_overlap=chunk_overlap,
                )
                results.append(res)
            progress.empty()
            for r in results:
                if r.status == "indexed":
                    st.success(f"**{r.document_name}**: {r.message}")
                elif r.status == "skipped_duplicate":
                    st.info(f"**{r.document_name}**: {r.message}")
                else:
                    st.warning(f"**{r.document_name}**: {r.message}")
            st.rerun()

    with col_corpus:
        local_files = sorted(
            p for p in cfg.documents_dir.iterdir()
            if p.is_file() and p.suffix.lower() in {".pdf", ".txt", ".md", ".markdown"}
        ) if cfg.documents_dir.exists() else []
        st.write(f"**Local Corpus (`data/documents/`):** {len(local_files)} file(s) available")
        if st.button("Index Local Corpus", disabled=len(local_files) == 0):
            progress = st.progress(0.0, text="Indexing local documents...")

            def _on_progress(idx: int, total: int, name: str) -> None:
                progress.progress(idx / total, text=f"Indexing {name} ({idx}/{total})...")

            results = ingest_directory(
                directory=cfg.documents_dir,
                embedder=embedder,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                progress_callback=_on_progress,
            )
            progress.empty()
            indexed = sum(1 for r in results if r.status == "indexed")
            dups = sum(1 for r in results if r.status == "skipped_duplicate")
            errors = sum(1 for r in results if r.status == "error")
            st.success(
                fCorpus_msg := f"Processed {len(results)} files — Indexed: {indexed}, Skipped duplicates: {dups}, Errors: {errors}"
            )
            st.rerun()

    st.divider()
    st.subheader("Indexed Documents")
    docs = list_documents()
    if not docs:
        st.info("No documents indexed yet. Upload files or click **Index Local Corpus** above.")
        return

    df = pd.DataFrame(docs)[
        ["id", "document_name", "file_type", "num_pages", "num_chunks", "indexed_at"]
    ]
    df.columns = ["ID", "Document Name", "Type", "Pages", "Chunks", "Indexed At"]
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.subheader("Remove or Re-index a Document")
    doc_options = {f"{d['document_name']} (ID {d['id']}, {d['num_chunks']} chunks)": d for d in docs}
    selected_label = st.selectbox("Select document", options=list(doc_options.keys()))
    selected_doc = doc_options[selected_label]

    c_del, c_reidx, _ = st.columns([1, 1, 3])
    with c_del:
        if st.button("Remove Document", type="secondary"):
            delete_document(selected_doc["id"])
            st.success(f"Removed '{selected_doc['document_name']}'.")
            st.rerun()

    with c_reidx:
        local_match = cfg.documents_dir / selected_doc["document_name"]
        can_reindex = local_match.is_file()
        if st.button(
            "Re-index Document",
            disabled=not can_reindex,
            help="Re-indexes from data/documents/ if present locally." if not can_reindex else None,
        ):
            res = ingest_file(
                file_path=local_match,
                source_url=selected_doc.get("source_url"),
                embedder=embedder,
                chunk_size=chunk_size,
                chunk_overlap=chunk_overlap,
                replace_existing=True,
            )
            st.success(f"Re-indexed '{res.document_name}': {res.message}")
            st.rerun()


def render_semantic_search(db_ok: bool, embedder: LocalEmbedder) -> None:
    """Section C — Semantic Search."""
    st.header("Semantic Search")
    if not db_ok:
        st.warning("Connect to PostgreSQL + pgvector to run semantic search.")
        return

    docs = list_documents()
    doc_names = ["All Documents"] + sorted(d["document_name"] for d in docs)

    with st.form("search_form"):
        query = st.text_input(
            "Enter a technical question or topic",
            placeholder="e.g. How do I handle failed Kafka consumers?",
        )
        c1, c2, c3 = st.columns([1, 2, 1])
        with c1:
            top_k = st.selectbox("Top-K results", options=[3, 5, 10], index=1)
        with c2:
            doc_filter_choice = st.selectbox("Filter by document", options=doc_names)
        with c3:
            st.write("")
            st.write("")
            submitted = st.form_submit_button("Search", type="primary", use_container_width=True)

    if submitted:
        if not query.strip():
            st.warning("Please enter a search query.")
        else:
            doc_filter: Optional[str] = (
                None if doc_filter_choice == "All Documents" else doc_filter_choice
            )
            engine = SemanticSearchEngine(embedder=embedder)
            with st.spinner("Searching vector index..."):
                response = engine.search(query=query, top_k=top_k, document_filter=doc_filter)
            st.session_state.last_response = response
            st.session_state.search_history.insert(
                0,
                {
                    "Query": response.query,
                    "Results": len(response.results),
                    "Duration (ms)": response.duration_ms,
                    "Top-K": response.top_k,
                    "Filter": doc_filter_choice,
                },
            )

    response = st.session_state.last_response
    if response is not None:
        st.caption(
            f"Showing {len(response.results)} result(s) for **\"{response.query}\"** "
            f"in **{response.duration_ms:.2f} ms**."
        )
        if not response.results:
            st.info("No matching passages found. Make sure documents are indexed.")
            return

        for res in response.results:
            page_label = f"Page {res.page_number}" if res.page_number else "N/A"
            preview_text = (
                res.chunk_text[:450] + "..." if len(res.chunk_text) > 450 else res.chunk_text
            )
            highlighted_html = highlight_query_terms(preview_text, response.query)

            st.markdown(
                f"""
                <div class="result-card">
                    <div class="result-meta">
                        <strong>Rank #{res.rank}</strong> &nbsp;|&nbsp;
                        <strong>Document:</strong> {res.document_name} &nbsp;|&nbsp;
                        <strong>{page_label}</strong> &nbsp;|&nbsp;
                        <strong>Cosine Similarity:</strong> {res.similarity_score:.4f}
                    </div>
                    <div>{highlighted_html}</div>
                </div>
                """,
                unsafe_allow_html=True,
            )
            with st.expander(f"Expand full passage (Rank #{res.rank} — {res.document_name})"):
                st.write(res.chunk_text)


def render_search_history() -> None:
    """Section D — Search History."""
    st.header("Search History")
    history: List[dict] = st.session_state.search_history
    if not history:
        st.info("No searches executed in this session yet.")
        return

    df = pd.DataFrame(history)
    st.dataframe(df[["Query", "Results", "Duration (ms)", "Top-K", "Filter"]], use_container_width=True, hide_index=True)
    if st.button("Clear History"):
        st.session_state.search_history = []
        st.rerun()


def render_evaluation(db_ok: bool, embedder: LocalEmbedder) -> None:
    """Section E — Evaluation."""
    st.header("Retrieval Evaluation")
    st.info(
        "Relevance labels in `data/evaluation_queries.json` are manually prepared for this "
        "small demonstration dataset. Metrics are computed live against PostgreSQL + pgvector."
    )

    if not db_ok:
        st.warning("Connect to PostgreSQL + pgvector and index the corpus before running evaluation.")
        return

    queries = load_evaluation_queries()
    st.write(f"Loaded **{len(queries)}** labeled evaluation queries.")

    if st.button("Run Evaluation", type="primary"):
        engine = SemanticSearchEngine(embedder=embedder)
        with st.spinner("Running evaluation queries against pgvector..."):
            summary = run_evaluation(engine=engine, save_report=True)
        st.session_state.eval_summary = summary

    summary: Optional[EvaluationSummary] = st.session_state.eval_summary
    if summary is None:
        return

    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Recall@5", f"{summary.recall_at_5:.2%}")
    m2.metric("Recall@10", f"{summary.recall_at_10:.2%}")
    m3.metric("MRR", f"{summary.mrr:.4f}")
    m4.metric("Avg Latency", f"{summary.avg_latency_ms:.2f} ms")

    rows = []
    for r in summary.results:
        rows.append(
            {
                "ID": r.query_id,
                "Query": r.query,
                "Expected": ", ".join(r.expected_documents),
                "Top-1 Retrieved": r.retrieved_documents[0] if r.retrieved_documents else "None",
                "Top-1 Score": r.top_1_score,
                "Hit@5": r.hit_at_5,
                "Hit@10": r.hit_at_10,
                "RR": r.reciprocal_rank,
                "Latency (ms)": r.latency_ms,
            }
        )
    eval_df = pd.DataFrame(rows)
    st.subheader("Individual Query Results")
    st.dataframe(eval_df, use_container_width=True, hide_index=True)

    fig = px.bar(
        eval_df,
        x="ID",
        y="RR",
        color="Hit@5",
        title="Reciprocal Rank by Evaluation Query",
        labels={"RR": "Reciprocal Rank"},
    )
    st.plotly_chart(fig, use_container_width=True)

    st.subheader("Successful vs. Unsuccessful Retrieval Examples")
    successes = [r for r in summary.results if r.hit_at_5]
    failures = [r for r in summary.results if not r.hit_at_5]

    c_ok, c_fail = st.columns(2)
    with c_ok:
        st.markdown(f"**Successful (Hit@5): {len(successes)}**")
        for r in successes[:3]:
            st.success(
                f"**{r.query}**\n\nExpected: `{', '.join(r.expected_documents)}` | "
                f"Top-1: `{r.retrieved_documents[0] if r.retrieved_documents else 'None'}` "
                f"(RR={r.reciprocal_rank:.2f})"
            )
    with c_fail:
        st.markdown(f"**Unsuccessful (Miss@5): {len(failures)}**")
        if not failures:
            st.info("All evaluation queries matched within Top-5!")
        for r in failures[:3]:
            st.error(
                f"**{r.query}**\n\nExpected: `{', '.join(r.expected_documents)}` | "
                f"Top-1: `{r.retrieved_documents[0] if r.retrieved_documents else 'None'}`"
            )


def main() -> None:
    init_session_state()
    cfg = get_settings()

    st.title("Semantic Knowledge Search")
    st.caption("Find relevant technical knowledge using vector similarity search.")

    with st.sidebar:
        st.header("Configuration")
        chunk_size = st.number_input("Chunk Size (tokens)", min_value=100, max_value=1500, value=cfg.chunk_size, step=50)
        chunk_overlap = st.number_input("Chunk Overlap (tokens)", min_value=0, max_value=300, value=cfg.chunk_overlap, step=15)
        if chunk_overlap >= chunk_size:
            st.error("Chunk overlap must be smaller than chunk size.")
        if st.button("Retry DB Connection"):
            st.rerun()
        if st.button("Initialize DB Schema"):
            try:
                init_schema(cfg)
                st.success("Database schema initialized.")
                st.rerun()
            except DatabaseConnectionError as exc:
                st.error(str(exc))

    db_ok, db_msg = check_connection(cfg)
    embedder = load_embedder(cfg.embedding_model)

    render_dashboard_overview(
        db_ok=db_ok,
        db_msg=db_msg,
        model_name=cfg.embedding_model,
        device_label=embedder.device,
    )

    tab_search, tab_docs, tab_history, tab_eval = st.tabs(
        ["Semantic Search", "Document Management", "Search History", "Evaluation"]
    )

    with tab_search:
        render_semantic_search(db_ok=db_ok, embedder=embedder)

    with tab_docs:
        render_document_management(
            db_ok=db_ok,
            embedder=embedder,
            chunk_size=int(chunk_size),
            chunk_overlap=int(chunk_overlap),
        )

    with tab_history:
        render_search_history()

    with tab_eval:
        render_evaluation(db_ok=db_ok, embedder=embedder)


if __name__ == "__main__":
    main()
