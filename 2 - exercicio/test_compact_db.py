import sqlite3
import tempfile
import threading
import unittest
from pathlib import Path

from compact_db import CompactDB


class CompactDBTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.path = Path(self.temp_dir.name) / "data.sqlite"
        self.db = CompactDB(self.path)

    def tearDown(self) -> None:
        self.temp_dir.cleanup()

    def test_compaction_reclaims_space_and_preserves_entries(self) -> None:
        expected = {f"key-{i}".encode(): b"x" * 4096 for i in range(80)}
        self.db.put_many(("main", key, value) for key, value in expected.items())
        with sqlite3.connect(self.path) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")

        for key in list(expected)[:70]:
            self.db.delete("main", key)
            del expected[key]
        with sqlite3.connect(self.path) as connection:
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        before = self.path.stat().st_size

        self.db.compact()

        self.assertLess(self.path.stat().st_size, before)
        reopened = CompactDB(self.path)
        for key, value in expected.items():
            self.assertEqual(reopened.get("main", key), value)
        self.assertEqual(reopened.integrity_check(), "ok")

    def test_cancelled_compaction_leaves_database_usable(self) -> None:
        self.db.put("main", b"key", b"value")
        cancel = threading.Event()
        cancel.set()

        with self.assertRaises(InterruptedError):
            self.db.compact(cancel)

        reopened = CompactDB(self.path)
        self.assertEqual(reopened.get("main", b"key"), b"value")
        self.assertEqual(reopened.integrity_check(), "ok")

    def test_committed_writes_survive_concurrent_compaction(self) -> None:
        self.db.put_many(
            ("main", f"initial-{i}".encode(), b"x" * 2048)
            for i in range(200)
        )
        failures: list[BaseException] = []

        def write_entries() -> None:
            try:
                for i in range(30):
                    self.db.put("concurrent", str(i).encode(), str(i).encode())
            except BaseException as error:
                failures.append(error)

        writer = threading.Thread(target=write_entries)
        writer.start()
        self.db.compact()
        writer.join(timeout=10)

        self.assertFalse(writer.is_alive(), "writer did not finish")
        self.assertEqual(failures, [])
        reopened = CompactDB(self.path)
        for i in range(30):
            value = str(i).encode()
            self.assertEqual(reopened.get("concurrent", value), value)
        self.assertEqual(reopened.integrity_check(), "ok")

    def test_put_many_is_atomic(self) -> None:
        with self.assertRaises(TypeError):
            self.db.put_many(
                [
                    ("main", b"valid", b"value"),
                    ("main", "invalid", b"value"),  # SQLite rejects text for BLOB.
                ]
            )

        self.assertIsNone(self.db.get("main", b"valid"))


if __name__ == "__main__":
    unittest.main()
