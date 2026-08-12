from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.serde.jsonplus import JsonPlusSerializer
from langgraph.checkpoint.sqlite import SqliteSaver

from app.config import PROJECT_ROOT


DEFAULT_CHECKPOINT_PATH = PROJECT_ROOT / "data" / "langgraph_checkpoints.sqlite"
_CHECKPOINT_INIT_LOCK = threading.Lock()


def new_thread_id() -> str:
    """Return the isolated LangGraph thread identifier for one research task."""

    return str(uuid4())


def _strict_serializer() -> JsonPlusSerializer:
    return JsonPlusSerializer(
        pickle_fallback=False,
        allowed_json_modules=(),
        allowed_msgpack_modules=(),
    )


@contextmanager
def open_sqlite_checkpointer(path: Path | None = None) -> Iterator[SqliteSaver]:
    """Open a task-scoped SQLite checkpointer and close it after invocation."""

    database_path = path or DEFAULT_CHECKPOINT_PATH
    database_path.parent.mkdir(parents=True, exist_ok=True)
    connection: sqlite3.Connection | None = None
    try:
        with _CHECKPOINT_INIT_LOCK:
            connection = sqlite3.connect(
                str(database_path),
                check_same_thread=False,
                timeout=30.0,
            )
            connection.execute("PRAGMA busy_timeout=30000")
            connection.execute("PRAGMA journal_mode=WAL")
            checkpointer = SqliteSaver(connection, serde=_strict_serializer())
            checkpointer.setup()
        yield checkpointer
    finally:
        if connection is not None:
            connection.close()


__all__ = [
    "DEFAULT_CHECKPOINT_PATH",
    "new_thread_id",
    "open_sqlite_checkpointer",
]
