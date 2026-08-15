"""
Memory layer: Redis cache + ChromaDB vector memory.

Both backends are OPTIONAL. When Redis / ChromaDB are not reachable the
module transparently falls back to in-memory implementations so the MVP
keeps working in any environment.
"""
from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Optional

from core.config import settings

logger = logging.getLogger("omnicore.memory")


class Cache:
    """TTL cache backed by Redis when available, otherwise in-memory."""

    def __init__(self, url: str = ""):
        self._client = None
        self._lock = threading.Lock()
        self._store: dict[str, tuple[float, Any]] = {}
        self._init_redis(url)

    def _init_redis(self, url: str) -> None:
        if not url:
            logger.info("Redis not configured - using in-memory cache")
            return
        try:
            import redis

            client = redis.Redis.from_url(url, socket_connect_timeout=2, decode_responses=True)
            client.ping()
            self._client = client
            logger.info("Redis cache connected: %s", url)
        except Exception as exc:  # noqa: BLE001
            logger.warning("Redis unavailable (%s) - using in-memory cache", exc)

    def get(self, key: str) -> Optional[Any]:
        if self._client is not None:
            try:
                raw = self._client.get(key)
                return json.loads(raw) if raw else None
            except Exception as exc:  # noqa: BLE001
                logger.warning("Redis get failed (%s), falling back", exc)
        with self._lock:
            item = self._store.get(key)
            if item is None:
                return None
            expires_at, value = item
            if expires_at and time.time() > expires_at:
                del self._store[key]
                return None
            return value

    def set(self, key: str, value: Any, ttl: int = 86400) -> None:
        if self._client is not None:
            try:
                self._client.setex(key, ttl, json.dumps(value, default=str))
                return
            except Exception as exc:  # noqa: BLE001
                logger.warning("Redis set failed (%s), falling back", exc)
        with self._lock:
            self._store[key] = (time.time() + ttl if ttl else 0, value)

    def delete(self, key: str) -> None:
        if self._client is not None:
            try:
                self._client.delete(key)
                return
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            self._store.pop(key, None)

    def clear(self) -> None:
        if self._client is not None:
            try:
                self._client.flushdb()
                return
            except Exception:  # noqa: BLE001
                pass
        with self._lock:
            self._store.clear()


class VectorMemory:
    """ChromaDB-backed memory with an in-memory fallback."""

    def __init__(self, path: str = ""):
        self._client = None
        self._collection = None
        self._rows: list[dict[str, Any]] = []
        self._init_chroma(path)

    def _init_chroma(self, path: str) -> None:
        try:
            import chromadb

            client = chromadb.Client(chromadb.config.Settings(
                chroma_db_impl="duckdb+parquet",
                persist_directory=path or None,
                anonymized_telemetry=False,
            ))
            self._collection = client.get_or_create_collection("omnicore_memory")
            self._client = client
            logger.info("ChromaDB memory ready at %s", path or "(ephemeral)")
        except Exception as exc:  # noqa: BLE001
            logger.warning("ChromaDB unavailable (%s) - using in-memory memory", exc)

    def add(self, text: str, metadata: Optional[dict] = None) -> None:
        metadata = metadata or {}
        if self._collection is not None:
            try:
                self._collection.add(
                    ids=[str(int(time.time() * 1000))],
                    documents=[text],
                    metadatas=[metadata],
                )
                return
            except Exception as exc:  # noqa: BLE001
                logger.warning("Chroma add failed (%s), falling back", exc)
        self._rows.append({"text": text, "metadata": metadata, "ts": time.time()})

    def search(self, query: str, top_k: int = 3) -> list[dict[str, Any]]:
        if self._collection is not None:
            try:
                res = self._collection.query(query_texts=[query], n_results=top_k)
                docs = (res.get("documents") or [[]])[0]
                metas = (res.get("metadatas") or [[]])[0]
                return [
                    {"text": d, "metadata": m or {}}
                    for d, m in zip(docs, metas)
                ]
            except Exception as exc:  # noqa: BLE001
                logger.warning("Chroma search failed (%s), falling back", exc)
        # Naive in-memory fallback: return recent rows that mention a token.
        tokens = set(query.lower().split())
        scored = []
        for row in reversed(self._rows):
            score = sum(1 for t in tokens if t in row["text"].lower())
            scored.append((score, row))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [r for s, r in scored[:top_k]]


cache = Cache(settings.REDIS_URL)
vector_memory = VectorMemory(settings.CHROMADB_PATH)
