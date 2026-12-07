"""A small durable key-value database with SQLite-backed compaction."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterable
from contextlib import contextmanager
from os import PathLike
from pathlib import Path
from typing import Iterator


Entry = tuple[str, bytes, bytes]


class CompactDB:
    """Persistent key-value storage.

    Every write is committed with SQLite's FULL synchronous setting. Readers
    and writers use independent connections; SQLite coordinates access while
    ``compact`` runs. A cancelled compaction leaves the database usable.
    """

    def __init__(self, path: str | PathLike[str], *, timeout: float = 30.0) -> None:
        self.path = Path(path)
        self.timeout = timeout
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS entries (
                    bucket TEXT NOT NULL,
                    key BLOB NOT NULL,
                    value BLOB NOT NULL,
                    PRIMARY KEY (bucket, key)
                ) WITHOUT ROWID
                """
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=self.timeout)
        connection.execute("PRAGMA synchronous = FULL")
        return connection

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def put(self, bucket: str, key: bytes, value: bytes) -> None:
        self.put_many(((bucket, key, value),))

    def put_many(self, entries: Iterable[Entry]) -> None:
        """Store entries atomically; duplicate bucket/key pairs use the last value."""
        batch = list(entries)
        if any(
            not isinstance(bucket, str)
            or not isinstance(key, bytes)
            or not isinstance(value, bytes)
            for bucket, key, value in batch
        ):
            raise TypeError("entries must contain (str, bytes, bytes) tuples")
        with self._connection() as connection:
            connection.executemany(
                """
                INSERT INTO entries (bucket, key, value)
                VALUES (?, ?, ?)
                ON CONFLICT (bucket, key) DO UPDATE SET value = excluded.value
                """,
                batch,
            )

    def get(self, bucket: str, key: bytes) -> bytes | None:
        with self._connection() as connection:
            row = connection.execute(
                "SELECT value FROM entries WHERE bucket = ? AND key = ?",
                (bucket, key),
            ).fetchone()
        return None if row is None else bytes(row[0])

    def delete(self, bucket: str, key: bytes) -> bool:
        with self._connection() as connection:
            cursor = connection.execute(
                "DELETE FROM entries WHERE bucket = ? AND key = ?",
                (bucket, key),
            )
        return cursor.rowcount > 0

    def compact(self, cancel: threading.Event | None = None) -> None:
        """Reclaim unused pages; cancellation raises InterruptedError.

        SQLite VACUUM is atomic with respect to process failure. SQLite may
        briefly block writers while it runs; readers continue under WAL mode.
        """
        if cancel is not None and cancel.is_set():
            raise InterruptedError("database compaction was cancelled")
        with self._connection() as connection:
            if cancel is not None:
                connection.set_progress_handler(
                    lambda: 1 if cancel.is_set() else 0,
                    1000,
                )
            try:
                connection.execute("VACUUM")
                connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            except sqlite3.OperationalError as error:
                if cancel is not None and cancel.is_set():
                    raise InterruptedError("database compaction was cancelled") from error
                raise
            finally:
                if cancel is not None:
                    connection.set_progress_handler(None, 0)

    def integrity_check(self) -> str:
        with self._connection() as connection:
            row = connection.execute("PRAGMA integrity_check").fetchone()
        if row is None:
            raise RuntimeError("SQLite integrity check returned no result")
        return str(row[0])
