from __future__ import annotations

from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest

from workflow_skill_router.local_database import LocalDatabase


class LocalDatabaseTests(unittest.TestCase):
    def setUp(self) -> None:
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "router.db"
        with closing(sqlite3.connect(self.path)) as connection:
            connection.execute("CREATE TABLE item(name TEXT PRIMARY KEY)")
            connection.commit()

    def _names(self) -> list[str]:
        with closing(sqlite3.connect(self.path)) as connection:
            return [row[0] for row in connection.execute("SELECT name FROM item ORDER BY name")]

    def _databases(self):
        for shared in (False, True):
            database = LocalDatabase(self.path)
            if shared:
                database.keep_open()
            try:
                with self.subTest(shared=shared):
                    yield database, f"shared-{shared}"
            finally:
                database.close()

    def test_write_commits_on_success_and_is_visible_to_other_connections(self) -> None:
        for database, name in self._databases():
            with database.write() as connection:
                connection.execute("INSERT INTO item VALUES (?)", (name,))
            self.assertIn(name, self._names())

    def test_write_rolls_back_and_stays_usable_after_an_exception(self) -> None:
        for database, name in self._databases():
            with self.assertRaisesRegex(RuntimeError, "stop"):
                with database.write() as connection:
                    connection.execute("INSERT INTO item VALUES (?)", (f"lost-{name}",))
                    raise RuntimeError("stop")
            self.assertNotIn(f"lost-{name}", self._names())
            with database.write() as connection:
                connection.execute("INSERT INTO item VALUES (?)", (f"kept-{name}",))
            self.assertIn(f"kept-{name}", self._names())

    def test_shared_connection_never_blocks_other_writers_and_sees_their_commits(self) -> None:
        database = LocalDatabase(self.path)
        self.addCleanup(database.close)
        database.keep_open()
        with database.read() as connection:
            self.assertEqual([], connection.execute("SELECT name FROM item").fetchall())
        with closing(sqlite3.connect(self.path, timeout=0.2)) as other:
            other.execute("INSERT INTO item VALUES ('other')")
            other.commit()
        with database.read() as connection:
            self.assertEqual("other", connection.execute("SELECT name FROM item").fetchone()["name"])

    def test_foreign_keys_are_enforced_for_every_connection(self) -> None:
        for database, _ in self._databases():
            with database.read() as connection:
                self.assertEqual(1, connection.execute("PRAGMA foreign_keys").fetchone()[0])


if __name__ == "__main__":
    unittest.main()
