"""Sentence-Transformers embedding generation with GPU/CPU auto-detection."""

import logging
from typing import Dict, List, Optional

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from src.config import get_settings

logger = logging.getLogger(__name__)

_MODEL_CACHE: Dict[str, SentenceTransformer] = {}


def detect_compute_device() -> str:
    """Return 'cuda' if a compatible NVIDIA GPU is usable, otherwise 'cpu'."""
    if not torch.cuda.is_available():
        return "cpu"
    try:
        # Verify kernel execution on the active GPU architecture
        probe = torch.zeros(1, device="cuda")
        _ = (probe + 1).item()
        return "cuda"
    except Exception as exc:
        logger.warning("CUDA detected but incompatible (%s); falling back to CPU.", exc)
        return "cpu"


def get_embedding_model(model_name: Optional[str] = None) -> SentenceTransformer:
    """Load and cache the SentenceTransformer model once per process."""
    cfg = get_settings()
    name = model_name or cfg.embedding_model
    if name not in _MODEL_CACHE:
        device = detect_compute_device()
        logger.info("Loading embedding model '%s' on device '%s'", name, device)
        _MODEL_CACHE[name] = SentenceTransformer(
            name,
            device=device,
            cache_folder=str(cfg.models_dir),
        )
    return _MODEL_CACHE[name]


class LocalEmbedder:
    """Wrapper around SentenceTransformer for batched document and query embeddings."""

    def __init__(
        self,
        model_name: Optional[str] = None,
        batch_size: int = 32,
        normalize: bool = True,
    ) -> None:
        cfg = get_settings()
        self.model_name = model_name or cfg.embedding_model
        self.batch_size = batch_size
        self.normalize = normalize
        self.model = get_embedding_model(self.model_name)

    @property
    def device(self) -> str:
        return str(self.model.device)

    @property
    def dimension(self) -> int:
        return int(self.model.get_sentence_embedding_dimension())

    def embed_texts(self, texts: List[str]) -> List[List[float]]:
        """Generate normalized embeddings for a list of text passages in batches."""
        if not texts:
            return []
        vectors: np.ndarray = self.model.encode(
            texts,
            batch_size=self.batch_size,
            normalize_embeddings=self.normalize,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return vectors.astype(np.float32).tolist()

    def embed_query(self, query: str) -> List[float]:
        """Generate a normalized embedding for a single search query."""
        cleaned = query.strip()
        if not cleaned:
            raise ValueError("Query must not be empty.")
        vector: np.ndarray = self.model.encode(
            cleaned,
            normalize_embeddings=self.normalize,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        return vector.astype(np.float32).tolist()
