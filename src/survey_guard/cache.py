from __future__ import annotations

import hashlib
import json
import os
import sqlite3
import threading
from pathlib import Path
from typing import Any


_INIT_LOCK = threading.Lock()


class SqliteResponseCache:
    """Small process-safe cache for deterministic local-model responses."""

    def __init__(self, path: str | Path | None = None) -> None:
        configured = path or os.getenv("LLM_CACHE_PATH", ".cache/llm_responses.sqlite3")
        self.path = Path(configured)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with _INIT_LOCK:
            self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30)
        connection.execute("PRAGMA busy_timeout=30000")
        return connection

    def _initialize(self) -> None:
        with self._connect() as connection:
            connection.execute("PRAGMA journal_mode=WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS responses (
                    cache_key TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                )
                """
            )

    @staticmethod
    def key(material: dict[str, Any]) -> str:
        canonical = json.dumps(material, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical.encode("utf-8")).hexdigest()

    def get(self, cache_key: str) -> str | None:
        with self._connect() as connection:
            row = connection.execute(
                "SELECT payload FROM responses WHERE cache_key = ?", (cache_key,)
            ).fetchone()
        return row[0] if row else None

    def put(self, cache_key: str, payload: str) -> None:
        with self._connect() as connection:
            connection.execute(
                "INSERT OR REPLACE INTO responses(cache_key, payload) VALUES (?, ?)",
                (cache_key, payload),
            )

