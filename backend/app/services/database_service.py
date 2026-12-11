
"""Conversation and knowledge-base storage on PostgreSQL (Supabase) or SQLite."""

import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Iterator

from app.config import ARCHIVE_RETENTION_DAYS, DATABASE_URL, SQLITE_PATH

logger = logging.getLogger(__name__)

MAX_HISTORY_MESSAGES = 12

USE_POSTGRES = bool(DATABASE_URL)
db_path = Path(SQLITE_PATH)


POSTGRES_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS conversations (
        id TEXT PRIMARY KEY,
        title TEXT NOT NULL DEFAULT 'New Chat',
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        archived_at TEXT
    )""",

    """CREATE TABLE IF NOT EXISTS messages (
        id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
        conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
        role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
        content TEXT NOT NULL,
        created_at TEXT NOT NULL
    )""",

    "ALTER TABLE conversations ADD COLUMN IF NOT EXISTS archived_at TEXT",
    "CREATE INDEX IF NOT EXISTS idx_messages_conversation_created ON messages(conversation_id, created_at)",
    "CREATE INDEX IF NOT EXISTS idx_conversations_archived ON conversations(archived_at)",

    """CREATE TABLE IF NOT EXISTS knowledge_documents (
        id TEXT PRIMARY KEY,
        filename TEXT NOT NULL,
        content_type TEXT NOT NULL,
        file_hash TEXT NOT NULL UNIQUE,
        status TEXT NOT NULL CHECK (
            status IN ('pending', 'processing', 'indexed', 'failed')
        ),
        page_count INTEGER,
        chunk_count INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL
    )""",

    """CREATE TABLE IF NOT EXISTS knowledge_chunks (
        chunk_id TEXT PRIMARY KEY,
        document_id TEXT NOT NULL
            REFERENCES knowledge_documents(id) ON DELETE CASCADE,
        chunk_index INTEGER NOT NULL,
        page_number INTEGER,
        start_index INTEGER,
        content TEXT NOT NULL,
        UNIQUE(document_id, chunk_index)
    )""",

    "CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_document ON knowledge_chunks(document_id)",
]


SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    title TEXT NOT NULL DEFAULT 'New Chat',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    archived_at TEXT
);

CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_messages_conversation_created
ON messages(conversation_id, created_at);

CREATE TABLE IF NOT EXISTS knowledge_documents (
    id TEXT PRIMARY KEY,
    filename TEXT NOT NULL,
    content_type TEXT NOT NULL,
    file_hash TEXT NOT NULL UNIQUE,
    status TEXT NOT NULL CHECK (
        status IN ('pending', 'processing', 'indexed', 'failed')
    ),
    page_count INTEGER,
    chunk_count INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS knowledge_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_id TEXT NOT NULL
        REFERENCES knowledge_documents(id) ON DELETE CASCADE,
    chunk_index INTEGER NOT NULL,
    page_number INTEGER,
    start_index INTEGER,
    content TEXT NOT NULL,
    UNIQUE(document_id, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_document
ON knowledge_chunks(document_id);
"""


class DatabaseUnavailable(Exception):
    """The database could not be reached or a query failed."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _purge_date(archived_at: str) -> str:
    return (
        datetime.fromisoformat(archived_at)
        + timedelta(days=ARCHIVE_RETENTION_DAYS)
    ).isoformat()


class _Connection:
    """Gives SQLite and PostgreSQL connections the same execute() interface."""

    def __init__(self, raw, postgres: bool):
        self.raw = raw
        self.postgres = postgres

    def execute(self, sql: str, params: tuple = ()):
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.raw.execute(sql, params)

    def executescript(self, script: str) -> None:
        self.raw.executescript(script)


_pool = None
_ready_key: str | None = None


def _current_key() -> str:
    return "postgres" if USE_POSTGRES else str(db_path)


def _postgres_pool():
    global _pool

    if _pool is None:
        from psycopg_pool import ConnectionPool

        _pool = ConnectionPool(
            DATABASE_URL,
            min_size=1,
            max_size=5,
            timeout=10,
            kwargs={"prepare_threshold": None, "connect_timeout": 10},
            check=ConnectionPool.check_connection,
            open=True,
        )

    return _pool


@contextmanager
def _raw_connect() -> Iterator[_Connection]:
    if USE_POSTGRES:
        with _postgres_pool().connection() as raw:
            yield _Connection(raw, postgres=True)
        return

    conn = sqlite3.connect(db_path, timeout=10)
    conn.execute("PRAGMA foreign_keys = ON")

    try:
        with conn:
            yield _Connection(conn, postgres=False)
    finally:
        conn.close()


@contextmanager
def _connect() -> Iterator[_Connection]:
    try:
        if _ready_key != _current_key():
            initialize_database()

        with _raw_connect() as conn:
            yield conn

    except DatabaseUnavailable:
        raise
    except Exception as exc:
        logger.error("Database operation failed: %s", exc)
        raise DatabaseUnavailable(
            "The database is not available right now."
        ) from exc


def database_kind() -> str:
    return "postgres" if USE_POSTGRES else "sqlite"


def initialize_database() -> None:
    global _ready_key

    try:
        if USE_POSTGRES:
            with _raw_connect() as conn:
                for statement in POSTGRES_SCHEMA:
                    conn.execute(statement)

        else:
            db_path.parent.mkdir(parents=True, exist_ok=True)

            with _raw_connect() as conn:
                conn.execute("PRAGMA journal_mode = WAL")
                conn.executescript(SQLITE_SCHEMA)

                columns = {
                    row[1]
                    for row in conn.execute(
                        "PRAGMA table_info(conversations)"
                    ).fetchall()
                }

                if "archived_at" not in columns:
                    conn.execute(
                        "ALTER TABLE conversations ADD COLUMN archived_at TEXT"
                    )

                conn.execute(
                    "CREATE INDEX IF NOT EXISTS idx_conversations_archived "
                    "ON conversations(archived_at)"
                )

    except Exception as exc:
        raise DatabaseUnavailable(
            "The database is not available right now."
        ) from exc

    _ready_key = _current_key()


def check_database() -> bool:
    try:
        with _connect() as conn:
            conn.execute("SELECT 1 FROM conversations LIMIT 1")
        return True
    except DatabaseUnavailable:
        return False


# ---------------------------------------------------------------------------
# Conversation operations
# ---------------------------------------------------------------------------

def ensure_conversation(session_id: str, title: str = "New Chat") -> None:
    now = _now()

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO conversations (id, title, created_at, updated_at)
            VALUES (?, ?, ?, ?)
            ON CONFLICT (id) DO NOTHING
            """,
            (session_id, title[:100] or "New Chat", now, now),
        )


def add_chat_message(session_id: str, role: str, content: str) -> None:
    if role not in {"user", "assistant"}:
        raise ValueError("Conversation role must be 'user' or 'assistant'.")

    ensure_conversation(
        session_id,
        content[:70] if role == "user" else "New Chat",
    )

    now = _now()

    with _connect() as conn:
        conn.execute(
            """
            INSERT INTO messages (conversation_id, role, content, created_at)
            VALUES (?, ?, ?, ?)
            """,
            (session_id, role, content, now),
        )

        if role == "user":
            conn.execute(
                """
                UPDATE conversations
                SET updated_at = ?,
                    archived_at = NULL,
                    title = CASE
                        WHEN title = 'New Chat' THEN ?
                        ELSE title
                    END
                WHERE id = ?
                """,
                (now, content[:70] or "New Chat", session_id),
            )
        else:
            conn.execute(
                """
                UPDATE conversations
                SET updated_at = ?, archived_at = NULL
                WHERE id = ?
                """,
                (now, session_id),
            )


def get_chat_history(session_id: str) -> list[dict[str, str]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, content
            FROM messages
            WHERE conversation_id = ?
            ORDER BY created_at DESC, id DESC
            LIMIT ?
            """,
            (session_id, MAX_HISTORY_MESSAGES),
        ).fetchall()

    return [
        {"role": role, "content": content}
        for role, content in reversed(rows)
    ]


def list_conversations(limit: int = 30) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.title,
                c.updated_at,
                (
                    SELECT content
                    FROM messages m
                    WHERE m.conversation_id = c.id
                      AND m.role = 'user'
                    ORDER BY m.created_at DESC, m.id DESC
                    LIMIT 1
                ) AS preview
            FROM conversations c
            WHERE c.archived_at IS NULL
            ORDER BY c.updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()

    return [
        {
            "session_id": row[0],
            "title": row[1],
            "updated_at": row[2],
            "preview": row[3] or "Start a conversation",
        }
        for row in rows
    ]


def archive_conversation(session_id: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            """
            UPDATE conversations
            SET archived_at = ?
            WHERE id = ? AND archived_at IS NULL
            """,
            (_now(), session_id),
        )

    return cursor.rowcount > 0


def restore_conversation(session_id: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            """
            UPDATE conversations
            SET archived_at = NULL
            WHERE id = ? AND archived_at IS NOT NULL
            """,
            (session_id,),
        )

    return cursor.rowcount > 0


def list_archived_conversations() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, title, archived_at
            FROM conversations
            WHERE archived_at IS NOT NULL
            ORDER BY archived_at DESC
            """
        ).fetchall()

    return [
        {
            "session_id": row[0],
            "title": row[1],
            "archived_at": row[2],
            "delete_at": _purge_date(row[2]),
        }
        for row in rows
    ]


def purge_expired_archives() -> int:
    cutoff = (
        datetime.now(timezone.utc)
        - timedelta(days=ARCHIVE_RETENTION_DAYS)
    ).isoformat()

    with _connect() as conn:
        cursor = conn.execute(
            """
            DELETE FROM conversations
            WHERE archived_at IS NOT NULL AND archived_at < ?
            """,
            (cutoff,),
        )

    return cursor.rowcount


def get_archive_status(session_id: str) -> dict[str, str] | None:
    with _connect() as conn:
        row = conn.execute(
            "SELECT archived_at FROM conversations WHERE id = ?",
            (session_id,),
        ).fetchone()

    if not row or not row[0]:
        return None

    return {
        "archived_at": row[0],
        "delete_at": _purge_date(row[0]),
    }


def rename_conversation(session_id: str, title: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            "UPDATE conversations SET title = ? WHERE id = ?",
            (title[:100], session_id),
        )

    return cursor.rowcount > 0


def delete_conversation(session_id: str) -> bool:
    with _connect() as conn:
        cursor = conn.execute(
            "DELETE FROM conversations WHERE id = ?",
            (session_id,),
        )

    return cursor.rowcount > 0


def get_conversation_messages(session_id: str) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT role, content, created_at
            FROM messages
            WHERE conversation_id = ?
            ORDER BY created_at, id
            """,
            (session_id,),
        ).fetchall()

    return [
        {
            "role": row[0],
            "content": row[1],
            "created_at": row[2],
        }
        for row in rows
    ]


# ---------------------------------------------------------------------------
# Knowledge-base document operations
# ---------------------------------------------------------------------------

def create_knowledge_document(
    document_id: str,
    filename: str,
    content_type: str,
    file_hash: str,
    page_count: int | None = None,
) -> tuple[dict[str, Any], bool]:
    """
    Create a document record.

    If the file hash already exists, return the existing document.
    Returns (document, created).
    """
    now = _now()

    with _connect() as conn:
        cursor = conn.execute(
            """
            INSERT INTO knowledge_documents (
                id, filename, content_type, file_hash,
                status, page_count, chunk_count,
                created_at, updated_at
            )
            VALUES (?, ?, ?, ?, 'pending', ?, 0, ?, ?)
            ON CONFLICT (file_hash) DO NOTHING
            """,
            (
                document_id,
                filename,
                content_type,
                file_hash,
                page_count,
                now,
                now,
            ),
        )

        created = cursor.rowcount == 1

        row = conn.execute(
            """
            SELECT id, filename, content_type, file_hash,
                   status, page_count, chunk_count,
                   created_at, updated_at
            FROM knowledge_documents
            WHERE file_hash = ?
            """,
            (file_hash,),
        ).fetchone()

        if row is None:
            raise DatabaseUnavailable(
                "Could not retrieve the knowledge-base document."
            )

    document = {
        "document_id": row[0],
        "filename": row[1],
        "content_type": row[2],
        "file_hash": row[3],
        "status": row[4],
        "page_count": row[5],
        "chunk_count": row[6],
        "created_at": row[7],
        "updated_at": row[8],
    }

    return document, created


def get_knowledge_document(document_id: str) -> dict[str, Any] | None:
    with _connect() as conn:
        row = conn.execute(
            """
            SELECT id, filename, content_type, file_hash,
                   status, page_count, chunk_count,
                   created_at, updated_at
            FROM knowledge_documents
            WHERE id = ?
            """,
            (document_id,),
        ).fetchone()

    if row is None:
        return None

    return {
        "document_id": row[0],
        "filename": row[1],
        "content_type": row[2],
        "file_hash": row[3],
        "status": row[4],
        "page_count": row[5],
        "chunk_count": row[6],
        "created_at": row[7],
        "updated_at": row[8],
    }


def list_knowledge_documents() -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT id, filename, content_type, file_hash,
                   status, page_count, chunk_count,
                   created_at, updated_at
            FROM knowledge_documents
            ORDER BY created_at DESC
            """
        ).fetchall()

    return [
        {
            "document_id": row[0],
            "filename": row[1],
            "content_type": row[2],
            "file_hash": row[3],
            "status": row[4],
            "page_count": row[5],
            "chunk_count": row[6],
            "created_at": row[7],
            "updated_at": row[8],
        }
        for row in rows
    ]


def update_knowledge_document_status(
    document_id: str,
    status: str,
    chunk_count: int | None = None,
) -> bool:
    allowed_statuses = {"pending", "processing", "indexed", "failed"}

    if status not in allowed_statuses:
        raise ValueError("Invalid knowledge document status.")

    if chunk_count is not None and chunk_count < 0:
        raise ValueError("Chunk count cannot be negative.")

    with _connect() as conn:
        if chunk_count is None:
            cursor = conn.execute(
                """
                UPDATE knowledge_documents
                SET status = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, _now(), document_id),
            )
        else:
            cursor = conn.execute(
                """
                UPDATE knowledge_documents
                SET status = ?, chunk_count = ?, updated_at = ?
                WHERE id = ?
                """,
                (status, chunk_count, _now(), document_id),
            )

    return cursor.rowcount > 0


def save_knowledge_chunks(
    document_id: str,
    chunks: list[dict[str, Any]],
) -> None:
    """Save extracted chunks for a document in one transaction."""
    with _connect() as conn:
        document = conn.execute(
            "SELECT id FROM knowledge_documents WHERE id = ?",
            (document_id,),
        ).fetchone()

        if document is None:
            raise ValueError("Knowledge-base document does not exist.")

        for chunk in chunks:
            if chunk.get("document_id") != document_id:
                raise ValueError("Chunk belongs to a different document.")

            conn.execute(
                """
                INSERT INTO knowledge_chunks (
                    chunk_id, document_id, chunk_index,
                    page_number, start_index, content
                )
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    chunk["chunk_id"],
                    document_id,
                    chunk["chunk_index"],
                    chunk.get("page_number"),
                    chunk.get("start_index"),
                    chunk["text"],
                ),
            )


def get_knowledge_chunks(document_id: str) -> list[dict[str, Any]]:
    with _connect() as conn:
        rows = conn.execute(
            """
            SELECT chunk_id, document_id, chunk_index,
                   page_number, start_index, content
            FROM knowledge_chunks
            WHERE document_id = ?
            ORDER BY chunk_index
            """,
            (document_id,),
        ).fetchall()

    return [
        {
            "chunk_id": row[0],
            "document_id": row[1],
            "chunk_index": row[2],
            "page_number": row[3],
            "start_index": row[4],
            "text": row[5],
        }
        for row in rows
    ]


def delete_knowledge_document(document_id: str) -> bool:
    """Delete a document and its chunks through ON DELETE CASCADE."""
    with _connect() as conn:
        cursor = conn.execute(
            "DELETE FROM knowledge_documents WHERE id = ?",
            (document_id,),
        )

    return cursor.rowcount > 0
