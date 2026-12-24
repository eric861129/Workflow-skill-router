"""Router-local SQLite 的連線與交易邊界。"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
import sqlite3


class LocalDatabase:
    """每次操作使用獨立連線；寫入一律在 `BEGIN IMMEDIATE` 交易內完成。"""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._anchor: sqlite3.Connection | None = None

    def keep_open(self) -> None:
        """為長駐行程保留一個閒置連線。

        SQLite 在最後一個連線關閉時會執行完整 checkpoint。沒有這個連線，每次工具呼叫
        都會付出一次 checkpoint；它不持有交易，也不影響其他行程讀寫。
        """

        if self._anchor is None:
            self._anchor = sqlite3.connect(self.path)
            self._anchor.execute("PRAGMA schema_version").fetchone()

    def close(self) -> None:
        if self._anchor is not None:
            self._anchor.close()
            self._anchor = None

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        with closing(sqlite3.connect(self.path)) as connection:
            connection.row_factory = sqlite3.Row
            yield connection

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """正常離開時 commit；區塊內拋出任何例外都 rollback 後原樣往外拋。"""

        with closing(sqlite3.connect(self.path, timeout=30.0)) as connection:
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")
            connection.execute("PRAGMA journal_mode = WAL")
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
            except BaseException:
                connection.rollback()
                raise
            connection.commit()


__all__ = ["LocalDatabase"]
