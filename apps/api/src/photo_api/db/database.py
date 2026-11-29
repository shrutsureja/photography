"""Connection pool and the transaction helper."""

import threading
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar

from psycopg import Connection
from psycopg.rows import TupleRow
from psycopg_pool import ConnectionPool

Conn = Connection[TupleRow]


class Database:
    """Hands out pooled connections. Inside `transaction()` every `connection()` is the same one."""

    def __init__(self, url: str, *, pooled: bool, max_size: int = 10) -> None:
        self._url = url
        self._pooled = pooled
        self._max_size = max_size
        self._pool: ConnectionPool[Conn] | None = None
        self._lock = threading.Lock()
        self._current: ContextVar[Conn | None] = ContextVar(f"photo_tx_{id(self)}", default=None)

    def _open_pool(self) -> ConnectionPool[Conn]:
        with self._lock:
            if self._pool is None:
                kwargs: dict[str, object] = {"autocommit": True}
                if self._pooled:
                    # A transaction pooler cannot keep prepared statements between transactions.
                    kwargs["prepare_threshold"] = None
                self._pool = ConnectionPool(
                    self._url,
                    kwargs=kwargs,
                    min_size=1,
                    max_size=self._max_size,
                    check=ConnectionPool.check_connection,
                    open=True,
                )
            return self._pool

    @contextmanager
    def connection(self) -> Generator[Conn]:
        current = self._current.get()
        if current is not None:
            yield current
            return
        with self._open_pool().connection() as conn:
            yield conn

    @contextmanager
    def transaction(self) -> Generator[None]:
        current = self._current.get()
        if current is not None:
            with current.transaction():
                yield
            return
        with self._open_pool().connection() as conn, conn.transaction():
            token = self._current.set(conn)
            try:
                yield
            finally:
                self._current.reset(token)

    def ping(self) -> None:
        with self._open_pool().connection(timeout=5) as conn:
            conn.execute("SELECT 1")

    def close(self) -> None:
        with self._lock:
            if self._pool is not None:
                self._pool.close()
                self._pool = None
