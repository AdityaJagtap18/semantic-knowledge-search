# Semantic Knowledge Search

A locally runnable semantic document search engine for technical documentation built with **Python**, **Sentence-Transformers** (`all-MiniLM-L6-v2`), **PostgreSQL + pgvector**, **PyMuPDF**, and **Streamlit**.

This is a pure vector retrieval application (not a conversational RAG chatbot): it embeds documents and queries into 384-dimensional vectors and returns ranked matching passages with cosine similarity scores.

## Features

- **Document Ingestion**: Supports PDF (via PyMuPDF preserving page numbers), TXT, and Markdown.
- **Sentence-Aware Chunking**: Configurable token chunk size (default `500`) and overlap (default `75`) without splitting sentences unnecessarily.
- **Duplicate Detection & Re-indexing**: SHA-256 content hashing prevents duplicate chunks; documents can be deleted or re-indexed from the UI.
- **Local Embeddings**: Uses `sentence-transformers/all-MiniLM-L6-v2` with automatic CUDA GPU detection and CPU fallback.
- **PostgreSQL + pgvector**: Stores chunks and `vector(384)` embeddings with an HNSW cosine index (`vector_cosine_ops`) and parameterized SQL queries.
- **Streamlit Dashboard**: Overview metrics, document management, ranked semantic search with query term highlighting, session search history, and retrieval evaluation (`Recall@5`, `Recall@10`, `MRR`, latency).

## Project Structure

```text
semantic-knowledge-search/
├── app.py
├── requirements.txt
├── docker-compose.yml
├── README.md
├── .env.example
├── database/
│   └── init.sql
├── data/
│   ├── documents/
│   └── evaluation_queries.json
├── models/
├── outputs/
├── src/
│   ├── config.py
│   ├── database.py
│   ├── document_loader.py
│   ├── chunker.py
│   ├── embedder.py
│   ├── ingestion.py
│   ├── search.py
│   └── evaluation.py
└── tests/
    ├── test_chunking.py
    ├── test_embeddings.py
    ├── test_search.py
    └── test_evaluation.py
```

## Quick Start

1. **Configure environment variables**:
   ```bash
   cp .env.example .env
   ```

2. **Start PostgreSQL with pgvector**:
   ```bash
   docker compose up -d
   ```

3. **Create a Python virtual environment and install dependencies**:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

4. **Run automated tests**:
   ```bash
   pytest -v
   ```

5. **Launch the Streamlit application**:
   ```bash
   streamlit run app.py
   ```

6. **Index & Search**:
   - Open the **Document Management** tab and click **Index Local Corpus** (or upload your own PDF/TXT/MD files).
   - Switch to **Semantic Search**, enter a technical question, choose Top-K (`3`, `5`, or `10`), and inspect ranked passages.
   - Switch to **Evaluation** and click **Run Evaluation** to measure `Recall@5`, `Recall@10`, `MRR`, and latency on the 20-query demonstration dataset.
