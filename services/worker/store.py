"""Idempotency stores: remember which keys have been fully processed."""

import sqlite3
from typing import Protocol


class IdempotencyStore(Protocol):
    def seen(self, key: str) -> bool: ...
    def mark(self, key: str) -> None: ...


class InMemoryStore:
    def __init__(self) -> None:
        self._keys: set[str] = set()

    def seen(self, key: str) -> bool:
        return key in self._keys

    def mark(self, key: str) -> None:
        self._keys.add(key)


class SqliteStore:
    """Survives restarts. Intended for a single worker instance."""

    def __init__(self, path: str) -> None:
        self._db = sqlite3.connect(path)
        with self._db:
            self._db.execute("CREATE TABLE IF NOT EXISTS processed (key TEXT PRIMARY KEY)")

    def seen(self, key: str) -> bool:
        row = self._db.execute("SELECT 1 FROM processed WHERE key = ?", (key,)).fetchone()
        return row is not None

    def mark(self, key: str) -> None:
        with self._db:
            self._db.execute("INSERT OR IGNORE INTO processed VALUES (?)", (key,))

    def close(self) -> None:
        self._db.close()
