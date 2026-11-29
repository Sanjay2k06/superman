"""Local Sentence-Transformers embedding service (independent of Groq)."""

import logging
import threading
from typing import List

from django.conf import settings

logger = logging.getLogger(__name__)

_model_lock = threading.Lock()
_cached_model = None
_cached_model_name = None


def get_embedding_model():
    """Lazily load and cache the local SentenceTransformer model."""
    global _cached_model, _cached_model_name
    model_name = getattr(settings, "EMBEDDING_MODEL", "all-MiniLM-L6-v2")
    with _model_lock:
        if _cached_model is None or _cached_model_name != model_name:
            from sentence_transformers import SentenceTransformer

            logger.info("Loading local embedding model: %s", model_name)
            try:
                _cached_model = SentenceTransformer(model_name, local_files_only=True)
            except Exception:
                _cached_model = SentenceTransformer(model_name)
            _cached_model_name = model_name
    return _cached_model


def embed_texts(texts: List[str]) -> List[List[float]]:
    """Generate normalized local dense embeddings for a list of strings."""
    if not texts:
        return []
    model = get_embedding_model()
    vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
    return [vec.tolist() for vec in vectors]


def embed_query(query: str) -> List[float]:
    """Generate a normalized embedding vector for a single search query."""
    vectors = embed_texts([query])
    return vectors[0] if vectors else []
