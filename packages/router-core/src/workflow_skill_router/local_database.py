"""Router-local SQLite 的連線與交易邊界。"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
import sqlite3


class LocalDatabase:
    """提供唯讀查詢與 `BEGIN IMMEDIATE` 寫入交易。

    預設每次操作使用獨立連線，離開時立即釋放檔案。長駐的單執行緒 bridge 呼叫
    `keep_open()` 後改為重用同一個連線：SQLite 關閉最後一個連線會執行 checkpoint，
    Windows 上寫入後重新開檔也有額外延遲，兩者都不該由每次工具呼叫承擔。
    閒置連線不持有交易，不影響其他行程讀寫；交易仍然每次 commit 或 rollback。
    """

    def __init__(self, path: Path) -> None:
        self.path = path
        self._shared: sqlite3.Connection | None = None
        self._keep_open = False

    def keep_open(self) -> None:
        """第一次使用後才保留連線，只啟動而未呼叫工具的行程不會佔用檔案。"""

        self._keep_open = True

    def close(self) -> None:
        self._keep_open = False
        if self._shared is not None:
            self._shared.close()
            self._shared = None

    @contextmanager
    def read(self) -> Iterator[sqlite3.Connection]:
        with self._connection() as connection:
            yield connection

    @contextmanager
    def write(self) -> Iterator[sqlite3.Connection]:
        """正常離開時 commit；區塊內拋出任何例外都 rollback 後原樣往外拋。"""

        with self._connection() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                yield connection
                connection.commit()
            except BaseException:
                connection.rollback()
                raise

    @contextmanager
    def _connection(self) -> Iterator[sqlite3.Connection]:
        if self._keep_open and self._shared is None:
            self._shared = self._connect()
        if self._shared is not None:
            yield self._shared
            return
        connection = self._connect()
        try:
            yield connection
        finally:
            connection.close()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=30.0)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        return connection


__all__ = ["LocalDatabase"]
