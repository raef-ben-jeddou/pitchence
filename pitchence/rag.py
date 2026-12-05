"""Retrieve investor-thesis passages for the Associate.

Primary: Chroma + sentence-transformers all-MiniLM-L6-v2 (local embeddings).
Fallback: if Chroma or the embedding model is unavailable (e.g. offline and the
model was never downloaded), return the profile's sections by keyword overlap.
The demo must never break because of RAG.
"""
from __future__ import annotations

import logging
import os
import re
import threading
from pathlib import Path

from .investors import INVESTOR_IDS, load_investor

log = logging.getLogger(__name__)
DB_DIR = Path(__file__).resolve().parent.parent / "chroma_db"
EMBED_MODEL = "all-MiniLM-L6-v2"

_collection = None
_backend = "unset"  # "chroma" | "keyword"
_lock = threading.Lock()


def _model_cached() -> bool:
    hub = Path(os.environ.get("HF_HOME", Path.home() / ".cache" / "huggingface")) / "hub"
    return any(hub.glob(f"models--sentence-transformers--{EMBED_MODEL}"))


def _chunks(investor_id: str) -> list[tuple[str, str]]:
    """(chunk_id, text) per profile section, heading kept in the text."""
    inv = load_investor(investor_id)
    return [(f"{investor_id}:{i}", f"{head}\n{body}") for i, (head, body) in enumerate(inv.sections())]


def _init_chroma():
    global _collection, _backend
    import chromadb
    from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

    client = chromadb.PersistentClient(path=str(DB_DIR))
    ef = SentenceTransformerEmbeddingFunction(model_name=EMBED_MODEL)
    col = client.get_or_create_collection("investor_profiles", embedding_function=ef)
    # (Re)index every investor so edits to profile.md are always picked up
    for inv_id in INVESTOR_IDS:
        items = _chunks(inv_id)
        col.upsert(ids=[i for i, _ in items], documents=[t for _, t in items],
                   metadatas=[{"investor_id": inv_id} for _ in items])
    _collection, _backend = col, "chroma"


def backend() -> str:
    _ensure()
    return _backend


def _ensure():
    global _backend
    with _lock:  # the background warm-up and a first query must not both initialise
        if _backend != "unset":
            return
        if _model_cached():
            # model already on disk: skip the Hugging Face network check (faster, works offline)
            os.environ.setdefault("HF_HUB_OFFLINE", "1")
        try:
            _init_chroma()
        except Exception as e:  # noqa: BLE001 - any failure -> keyword fallback
            log.warning("RAG: Chroma unavailable (%s); using keyword fallback", e)
            _backend = "keyword"


def warm_async() -> None:
    """Start loading the embedding model in the background so the UI is not blocked."""
    threading.Thread(target=_ensure, name="rag-warmup", daemon=True).start()


def _keyword(investor_id: str, query: str, k: int) -> list[str]:
    words = set(re.findall(r"[a-z]{4,}", query.lower()))
    scored = [(len(words & set(re.findall(r"[a-z]{4,}", t.lower()))), t) for _, t in _chunks(investor_id)]
    scored.sort(key=lambda x: -x[0])
    return [t for _, t in scored[:k]]


def retrieve(investor_id: str, query: str, k: int = 3) -> list[str]:
    _ensure()
    if _backend == "chroma":
        try:
            res = _collection.query(query_texts=[query], n_results=k, where={"investor_id": investor_id})
            return res["documents"][0]
        except Exception as e:  # noqa: BLE001
            log.warning("RAG query failed (%s); keyword fallback", e)
    return _keyword(investor_id, query, k)
