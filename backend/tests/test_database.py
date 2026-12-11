
from uuid import uuid4
import sqlite3

import pytest

from app.services import database_service as db


# ---------------------------------------------------------------------------
# Existing conversation database tests
# ---------------------------------------------------------------------------

def test_messages_are_saved_and_read_back_in_order():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "Where is my order?")
    db.add_chat_message(sid, "assistant", "Please share your order ID.")

    assert db.get_chat_history(sid) == [
        {"role": "user", "content": "Where is my order?"},
        {"role": "assistant", "content": "Please share your order ID."},
    ]
    assert [m["role"] for m in db.get_conversation_messages(sid)] == [
        "user", "assistant"
    ]


def test_first_user_message_becomes_the_title():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "I was charged twice")
    db.add_chat_message(sid, "assistant", "Sorry about that.")
    item = db.list_conversations()[0]

    assert item["title"] == "I was charged twice"
    assert item["preview"] == "I was charged twice"


def test_history_sent_to_llm_is_limited_to_12_messages():
    sid = str(uuid4())

    for i in range(10):
        db.add_chat_message(sid, "user", f"q{i}")
        db.add_chat_message(sid, "assistant", f"a{i}")

    assert len(db.get_chat_history(sid)) == 12
    assert len(db.get_conversation_messages(sid)) == 20


def test_delete_removes_messages_too():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "hello")

    assert db.delete_conversation(sid) is True
    assert db.get_conversation_messages(sid) == []
    assert db.delete_conversation(sid) is False


def test_invalid_role_is_rejected():
    with pytest.raises(ValueError):
        db.add_chat_message(str(uuid4()), "system", "nope")


def test_unreachable_database_raises_a_clean_error(monkeypatch, tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("x")

    monkeypatch.setattr(db, "db_path", blocker / "chat.db")
    monkeypatch.setattr(db, "_ready_key", None)

    with pytest.raises(db.DatabaseUnavailable):
        db.list_conversations()

    assert db.check_database() is False


# ---------------------------------------------------------------------------
# Archive, rename and database migration tests
# ---------------------------------------------------------------------------

from datetime import datetime, timedelta, timezone


def test_archive_restore_and_listing():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "hello")

    assert db.archive_conversation(sid) is True
    assert db.archive_conversation(sid) is False

    assert db.list_conversations() == []

    archived = db.list_archived_conversations()
    assert [a["session_id"] for a in archived] == [sid]

    status = db.get_archive_status(sid)
    assert status["delete_at"] > status["archived_at"]

    assert db.restore_conversation(sid) is True
    assert db.restore_conversation(sid) is False
    assert db.get_archive_status(sid) is None


def test_writing_in_an_archived_chat_restores_it():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "hello")
    db.archive_conversation(sid)
    db.add_chat_message(sid, "assistant", "I'm back")

    assert [c["session_id"] for c in db.list_conversations()] == [sid]


def test_purge_removes_only_expired_archives_and_their_messages():
    old, recent = str(uuid4()), str(uuid4())

    for sid in (old, recent):
        db.add_chat_message(sid, "user", "hi")
        db.archive_conversation(sid)

    with db._connect() as conn:
        conn.execute(
            "UPDATE conversations SET archived_at = ? WHERE id = ?",
            (
                (datetime.now(timezone.utc) - timedelta(days=31)).isoformat(),
                old,
            ),
        )

    assert db.purge_expired_archives() == 1
    assert db.get_conversation_messages(old) == []
    assert len(db.get_conversation_messages(recent)) == 1


def test_rename_changes_the_title():
    sid = str(uuid4())
    db.add_chat_message(sid, "user", "hello")

    assert db.rename_conversation(sid, "Order help") is True
    assert db.list_conversations()[0]["title"] == "Order help"
    assert db.rename_conversation(str(uuid4()), "x") is False


def test_an_older_database_without_the_archive_column_is_upgraded(
    tmp_path, monkeypatch
):
    old_db = tmp_path / "old.db"

    conn = sqlite3.connect(old_db)
    conn.executescript(
        """
        CREATE TABLE conversations (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL DEFAULT 'New Chat',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        INSERT INTO conversations
        VALUES ('old-chat', 'Old chat', '2026-01-01', '2026-01-01');
        """
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(db, "db_path", old_db)

    assert [c["session_id"] for c in db.list_conversations()] == ["old-chat"]
    assert db.archive_conversation("old-chat") is True


# ---------------------------------------------------------------------------
# Knowledge-base database schema tests
# ---------------------------------------------------------------------------

def test_knowledge_base_tables_are_created():
    with db._connect() as conn:
        document_tables = conn.execute(
            """
            SELECT name FROM sqlite_master
            WHERE type = 'table'
              AND name IN ('knowledge_documents', 'knowledge_chunks')
            """
        ).fetchall()

    assert {row[0] for row in document_tables} == {
        "knowledge_documents",
        "knowledge_chunks",
    }


def test_knowledge_documents_table_has_required_columns():
    with db._connect() as conn:
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(knowledge_documents)"
            ).fetchall()
        }

    assert columns == {
        "id",
        "filename",
        "content_type",
        "file_hash",
        "status",
        "page_count",
        "chunk_count",
        "created_at",
        "updated_at",
    }


def test_knowledge_chunks_table_has_required_columns():
    with db._connect() as conn:
        columns = {
            row[1]
            for row in conn.execute(
                "PRAGMA table_info(knowledge_chunks)"
            ).fetchall()
        }

    assert columns == {
        "chunk_id",
        "document_id",
        "chunk_index",
        "page_number",
        "start_index",
        "content",
    }


def test_knowledge_document_status_constraint():
    with db._connect() as conn:
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(
                """
                INSERT INTO knowledge_documents (
                    id, filename, content_type, file_hash,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    str(uuid4()),
                    "sample.txt",
                    "text/plain",
                    str(uuid4()),
                    "invalid_status",
                    db._now(),
                    db._now(),
                ),
            )


# ---------------------------------------------------------------------------
# Knowledge-base document database operation tests
# ---------------------------------------------------------------------------

def create_test_document():
    document_id = str(uuid4())
    file_hash = str(uuid4())

    document, created = db.create_knowledge_document(
        document_id=document_id,
        filename="sample.txt",
        content_type="text/plain",
        file_hash=file_hash,
        page_count=1,
    )

    return document, created, file_hash


def test_create_knowledge_document():
    document, created, _ = create_test_document()

    assert created is True
    assert document["document_id"]
    assert document["filename"] == "sample.txt"
    assert document["content_type"] == "text/plain"
    assert document["status"] == "pending"
    assert document["page_count"] == 1


def test_get_knowledge_document():
    document, created, _ = create_test_document()

    assert created is True

    retrieved = db.get_knowledge_document(document["document_id"])

    assert retrieved is not None
    assert retrieved["document_id"] == document["document_id"]
    assert retrieved["filename"] == "sample.txt"


def test_get_unknown_knowledge_document_returns_none():
    assert db.get_knowledge_document(str(uuid4())) is None


def test_duplicate_file_hash_reuses_existing_document():
    document_id = str(uuid4())
    file_hash = str(uuid4())

    first, first_created = db.create_knowledge_document(
        document_id=document_id,
        filename="original.txt",
        content_type="text/plain",
        file_hash=file_hash,
        page_count=1,
    )

    second, second_created = db.create_knowledge_document(
        document_id=str(uuid4()),
        filename="duplicate.txt",
        content_type="text/plain",
        file_hash=file_hash,
        page_count=1,
    )

    assert first_created is True
    assert second_created is False
    assert second["document_id"] == first["document_id"]
    assert second["filename"] == "original.txt"


def test_list_knowledge_documents():
    document, created, _ = create_test_document()

    assert created is True

    documents = db.list_knowledge_documents()
    document_ids = [item["document_id"] for item in documents]

    assert document["document_id"] in document_ids


def test_update_knowledge_document_status():
    document, created, _ = create_test_document()

    assert created is True

    db.update_knowledge_document_status(
        document["document_id"],
        status="indexed",
        chunk_count=2,
    )

    updated = db.get_knowledge_document(document["document_id"])

    assert updated["status"] == "indexed"
    assert updated["chunk_count"] == 2


def test_save_and_get_knowledge_chunks():
    document, created, _ = create_test_document()

    assert created is True

    chunks = [
        {
            "chunk_id": str(uuid4()),
            "document_id": document["document_id"],
            "chunk_index": 0,
            "page_number": 1,
            "start_index": 0,
            "text": "This is the first test chunk.",
        },
        {
            "chunk_id": str(uuid4()),
            "document_id": document["document_id"],
            "chunk_index": 1,
            "page_number": 1,
            "start_index": 30,
            "text": "This is the second test chunk.",
        },
    ]

    db.save_knowledge_chunks(document["document_id"], chunks)

    saved_chunks = db.get_knowledge_chunks(document["document_id"])

    assert len(saved_chunks) == 2
    assert saved_chunks[0]["text"] == "This is the first test chunk."
    assert saved_chunks[1]["text"] == "This is the second test chunk."

def test_get_knowledge_chunks_for_unknown_document_returns_empty_list():
    assert db.get_knowledge_chunks(str(uuid4())) == []


def test_delete_knowledge_document():
    document, created, _ = create_test_document()

    assert created is True

    db.save_knowledge_chunks(
        document["document_id"],
        [
            {
                "chunk_id": str(uuid4()),
                "document_id": document["document_id"],
                "chunk_index": 0,
                "page_number": 1,
                "start_index": 0,
                "text": "Test content.",
            }
        ],
    )

    assert db.delete_knowledge_document(document["document_id"]) is True
    assert db.get_knowledge_document(document["document_id"]) is None
    assert db.get_knowledge_chunks(document["document_id"]) == []
    assert db.delete_knowledge_document(document["document_id"]) is False
