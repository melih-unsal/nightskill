"""Text embeddings for L2 memory (stored in pgvector).

Providers (NIGHTSKILL_EMBEDDING_PROVIDER):
* `local` (default): Qwen/Qwen3-Embedding-0.6B through fastembed (ONNX, CPU).
  A top open-source model on MTEB, multilingual, free and private.
* `voyage`: Voyage AI, the embedding provider Anthropic recommends (Anthropic
  has no first-party embedding model). Needs VOYAGE_API_KEY.
* `hash`: deterministic hashed bag of words. No download; used in unit tests
  and as an automatic fallback if the local model cannot be loaded.

All providers produce NIGHTSKILL_EMBEDDING_DIM (default 1024) dimensional,
L2-normalised vectors. Switching provider needs `nightskill memory reembed`.
"""

from __future__ import annotations

import asyncio
import hashlib
import math
import os
import re
import threading
from typing import Sequence

import httpx

from nightskill.config import get_settings
from nightskill.log import get_logger

log = get_logger(__name__)

QUERY_INSTRUCTION = "Instruct: Given a question about how to use a software application, retrieve relevant notes\nQuery: "


def _normalise(v: Sequence[float]) -> list[float]:
    n = math.sqrt(sum(x * x for x in v)) or 1.0
    return [float(x) / n for x in v]


class HashEmbedder:
    name = "hash"

    def __init__(self, dim: int) -> None:
        self.dim = dim

    def _one(self, text: str) -> list[float]:
        v = [0.0] * self.dim
        tokens = re.findall(r"[a-z0-9+\-*/=]+", text.lower())
        grams = tokens + [f"{a} {b}" for a, b in zip(tokens, tokens[1:])]
        for tok in grams:
            h = int.from_bytes(hashlib.blake2b(tok.encode(), digest_size=8).digest(), "little")
            v[h % self.dim] += 1.0 if (h >> 32) & 1 else -1.0
        return _normalise(v)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._one(text)


class FastEmbedder:
    name = "local"

    def __init__(self, model: str, dim: int) -> None:
        from fastembed import TextEmbedding

        cache = os.environ.get("FASTEMBED_CACHE_PATH") or str(get_settings().data_dir / "cache" / "fastembed")
        self.model = TextEmbedding(model, cache_dir=cache)
        self.dim = dim
        self._lock = threading.Lock()

    def _fit(self, v: Sequence[float]) -> list[float]:
        v = list(v)[: self.dim]  # Qwen3 embeddings are Matryoshka trained: truncation is valid
        v += [0.0] * (self.dim - len(v))
        return _normalise(v)

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        with self._lock:
            return [self._fit(v) for v in self.model.passage_embed(list(texts))]

    def embed_query(self, text: str) -> list[float]:
        with self._lock:
            return self._fit(next(iter(self.model.query_embed([QUERY_INSTRUCTION + text]))))


class VoyageEmbedder:
    name = "voyage"

    def __init__(self, model: str, dim: int) -> None:
        self.model = model
        self.dim = dim
        self.key = os.environ.get("VOYAGE_API_KEY", "")
        if not self.key:
            raise RuntimeError("VOYAGE_API_KEY is not set")

    def _call(self, texts: Sequence[str], input_type: str) -> list[list[float]]:
        r = httpx.post(
            "https://api.voyageai.com/v1/embeddings",
            headers={"Authorization": f"Bearer {self.key}"},
            json={"input": list(texts), "model": self.model, "input_type": input_type, "output_dimension": self.dim},
            timeout=30,
        )
        r.raise_for_status()
        return [_normalise(d["embedding"]) for d in r.json()["data"]]

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        return self._call(texts, "document")

    def embed_query(self, text: str) -> list[float]:
        return self._call([text], "query")[0]


_embedder = None
_init_lock = threading.Lock()


def get_embedder():  # noqa: ANN201
    global _embedder
    if _embedder is not None:
        return _embedder
    with _init_lock:
        if _embedder is not None:
            return _embedder
        s = get_settings()
        provider = s.embedding_provider
        try:
            if provider == "voyage":
                _embedder = VoyageEmbedder(s.embedding_model if "voyage" in s.embedding_model else "voyage-4-lite", s.embedding_dim)
            elif provider == "local":
                _embedder = FastEmbedder(s.embedding_model, s.embedding_dim)
            else:
                _embedder = HashEmbedder(s.embedding_dim)
        except Exception as exc:  # noqa: BLE001
            log.warning("embedder_fallback_to_hash", provider=provider, error=str(exc)[:300])
            _embedder = HashEmbedder(s.embedding_dim)
        log.info("embedder_ready", provider=_embedder.name, dim=s.embedding_dim)
        return _embedder


def set_embedder(embedder) -> None:  # noqa: ANN001 - tests inject a HashEmbedder
    global _embedder
    _embedder = embedder


async def embed_documents(texts: Sequence[str]) -> list[list[float]]:
    if not texts:
        return []
    return await asyncio.to_thread(get_embedder().embed_documents, texts)


async def embed_query(text: str) -> list[float]:
    return await asyncio.to_thread(get_embedder().embed_query, text)
