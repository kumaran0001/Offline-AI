import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Generator

from app.config import settings


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@contextmanager
def get_db() -> Generator[sqlite3.Connection, None, None]:
    conn = sqlite3.connect(str(settings.DB_PATH), timeout=30.0, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_db() as conn:
        conn.execute("PRAGMA journal_mode = WAL;")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                title TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS messages (
                id TEXT PRIMARY KEY,
                session_id TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('user', 'assistant', 'system')),
                content TEXT NOT NULL,
                model_used TEXT,
                attached_file_ids TEXT NOT NULL DEFAULT '[]',
                sources TEXT NOT NULL DEFAULT '[]',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE CASCADE
            );

            CREATE INDEX IF NOT EXISTS idx_messages_session_created
                ON messages(session_id, created_at);

            CREATE TABLE IF NOT EXISTS uploaded_files (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                filename TEXT NOT NULL,
                stored_path TEXT NOT NULL,
                extracted_text_path TEXT,
                preview_path TEXT,
                extension TEXT NOT NULL,
                file_kind TEXT NOT NULL CHECK(file_kind IN ('document', 'image')),
                size_bytes INTEGER NOT NULL,
                page_count INTEGER,
                chunk_count INTEGER NOT NULL DEFAULT 0,
                ocr_used INTEGER NOT NULL DEFAULT 0,
                ocr_text_preview TEXT NOT NULL DEFAULT '',
                width INTEGER,
                height INTEGER,
                status TEXT NOT NULL DEFAULT 'ready',
                created_at TEXT NOT NULL,
                FOREIGN KEY (session_id) REFERENCES sessions(id) ON DELETE SET NULL
            );

            CREATE INDEX IF NOT EXISTS idx_files_session
                ON uploaded_files(session_id, created_at);

            CREATE TABLE IF NOT EXISTS app_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )

        # Seed default settings if missing
        defaults = {
            "chat_model": settings.DEFAULT_CHAT_MODEL,
            "vision_model": settings.DEFAULT_VISION_MODEL,
            "embed_model": settings.DEFAULT_EMBED_MODEL,
            "single_model_mode": json.dumps(settings.SINGLE_MODEL_MODE),
            "num_ctx": json.dumps(settings.OLLAMA_NUM_CTX),
            "top_k": json.dumps(settings.TOP_K_CHUNKS),
            "temperature": json.dumps(0.4),
        }
        for key, value in defaults.items():
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (key, value) VALUES (?, ?)",
                (key, value),
            )


def get_app_settings() -> dict[str, Any]:
    with get_db() as conn:
        rows = conn.execute("SELECT key, value FROM app_settings").fetchall()
    raw = {row["key"]: row["value"] for row in rows}

    def _parse(key: str, default: Any) -> Any:
        if key not in raw:
            return default
        try:
            return json.loads(raw[key])
        except json.JSONDecodeError:
            return raw[key]

    return {
        "chat_model": raw.get("chat_model", settings.DEFAULT_CHAT_MODEL),
        "vision_model": raw.get("vision_model", settings.DEFAULT_VISION_MODEL),
        "embed_model": raw.get("embed_model", settings.DEFAULT_EMBED_MODEL),
        "single_model_mode": bool(_parse("single_model_mode", settings.SINGLE_MODEL_MODE)),
        "num_ctx": int(_parse("num_ctx", settings.OLLAMA_NUM_CTX)),
        "top_k": int(_parse("top_k", settings.TOP_K_CHUNKS)),
        "temperature": float(_parse("temperature", 0.4)),
    }


def update_app_settings(updates: dict[str, Any]) -> dict[str, Any]:
    with get_db() as conn:
        for key, value in updates.items():
            if value is None:
                continue
            serialized = value if isinstance(value, str) else json.dumps(value)
            conn.execute(
                "INSERT INTO app_settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, serialized),
            )
    return get_app_settings()


# --- Sessions CRUD ---

def create_session(title: str | None = None) -> dict[str, Any]:
    session_id = str(uuid.uuid4())
    now = _utc_now()
    clean_title = (title or "New Chat").strip()[:120] or "New Chat"
    with get_db() as conn:
        conn.execute(
            "INSERT INTO sessions (id, title, created_at, updated_at) VALUES (?, ?, ?, ?)",
            (session_id, clean_title, now, now),
        )
    return {
        "id": session_id,
        "title": clean_title,
        "created_at": now,
        "updated_at": now,
        "message_count": 0,
        "file_count": 0,
    }


def list_sessions() -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT
                s.id,
                s.title,
                s.created_at,
                s.updated_at,
                (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
                (SELECT COUNT(*) FROM uploaded_files f WHERE f.session_id = s.id) AS file_count
            FROM sessions s
            ORDER BY s.updated_at DESC
            """
        ).fetchall()
    return [dict(r) for r in rows]


def get_session(session_id: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = conn.execute(
            """
            SELECT
                s.id,
                s.title,
                s.created_at,
                s.updated_at,
                (SELECT COUNT(*) FROM messages m WHERE m.session_id = s.id) AS message_count,
                (SELECT COUNT(*) FROM uploaded_files f WHERE f.session_id = s.id) AS file_count
            FROM sessions s
            WHERE s.id = ?
            """,
            (session_id,),
        ).fetchone()
    return dict(row) if row else None


def update_session_title(session_id: str, title: str) -> dict[str, Any] | None:
    now = _utc_now()
    clean_title = title.strip()[:120] or "New Chat"
    with get_db() as conn:
        cur = conn.execute(
            "UPDATE sessions SET title = ?, updated_at = ? WHERE id = ?",
            (clean_title, now, session_id),
        )
        if cur.rowcount == 0:
            return None
    return get_session(session_id)


def touch_session(session_id: str) -> None:
    with get_db() as conn:
        conn.execute(
            "UPDATE sessions SET updated_at = ? WHERE id = ?",
            (_utc_now(), session_id),
        )


def delete_session(session_id: str) -> bool:
    with get_db() as conn:
        cur = conn.execute("DELETE FROM sessions WHERE id = ?", (session_id,))
        return cur.rowcount > 0


# --- Messages CRUD ---

def add_message(
    session_id: str,
    role: str,
    content: str,
    model_used: str | None = None,
    attached_file_ids: list[str] | None = None,
    sources: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    msg_id = str(uuid.uuid4())
    now = _utc_now()
    file_ids_json = json.dumps(attached_file_ids or [])
    sources_json = json.dumps(sources or [])
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO messages (id, session_id, role, content, model_used, attached_file_ids, sources, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (msg_id, session_id, role, content, model_used, file_ids_json, sources_json, now),
        )
        conn.execute("UPDATE sessions SET updated_at = ? WHERE id = ?", (now, session_id))
    return {
        "id": msg_id,
        "session_id": session_id,
        "role": role,
        "content": content,
        "model_used": model_used,
        "attached_file_ids": attached_file_ids or [],
        "sources": sources or [],
        "created_at": now,
    }


def get_messages(session_id: str, limit: int = 100) -> list[dict[str, Any]]:
    with get_db() as conn:
        rows = conn.execute(
            """
            SELECT id, session_id, role, content, model_used, attached_file_ids, sources, created_at
            FROM messages
            WHERE session_id = ?
            ORDER BY created_at ASC
            LIMIT ?
            """,
            (session_id, limit),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["attached_file_ids"] = json.loads(item["attached_file_ids"] or "[]")
        item["sources"] = json.loads(item["sources"] or "[]")
        result.append(item)
    return result


# --- Files CRUD ---

def insert_uploaded_file(record: dict[str, Any]) -> dict[str, Any]:
    now = _utc_now()
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO uploaded_files (
                id, session_id, filename, stored_path, extracted_text_path, preview_path,
                extension, file_kind, size_bytes, page_count, chunk_count, ocr_used,
                ocr_text_preview, width, height, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                record["id"],
                record.get("session_id"),
                record["filename"],
                record["stored_path"],
                record.get("extracted_text_path"),
                record.get("preview_path"),
                record["extension"],
                record["file_kind"],
                record["size_bytes"],
                record.get("page_count"),
                record.get("chunk_count", 0),
                1 if record.get("ocr_used") else 0,
                record.get("ocr_text_preview", ""),
                record.get("width"),
                record.get("height"),
                record.get("status", "ready"),
                now,
            ),
        )
    return get_uploaded_file(record["id"])  # type: ignore[return-value]


def get_uploaded_file(file_id: str) -> dict[str, Any] | None:
    with get_db() as conn:
        row = conn.execute("SELECT * FROM uploaded_files WHERE id = ?", (file_id,)).fetchone()
    if not row:
        return None
    item = dict(row)
    item["ocr_used"] = bool(item["ocr_used"])
    return item


def get_uploaded_files_by_ids(file_ids: list[str]) -> list[dict[str, Any]]:
    if not file_ids:
        return []
    placeholders = ",".join("?" for _ in file_ids)
    with get_db() as conn:
        rows = conn.execute(
            f"SELECT * FROM uploaded_files WHERE id IN ({placeholders})",
            tuple(file_ids),
        ).fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["ocr_used"] = bool(item["ocr_used"])
        result.append(item)
    return result


def list_uploaded_files(session_id: str | None = None) -> list[dict[str, Any]]:
    with get_db() as conn:
        if session_id:
            rows = conn.execute(
                "SELECT * FROM uploaded_files WHERE session_id = ? OR session_id IS NULL ORDER BY created_at DESC",
                (session_id,),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM uploaded_files ORDER BY created_at DESC").fetchall()
    result = []
    for row in rows:
        item = dict(row)
        item["ocr_used"] = bool(item["ocr_used"])
        result.append(item)
    return result


def delete_uploaded_file(file_id: str) -> dict[str, Any] | None:
    existing = get_uploaded_file(file_id)
    if not existing:
        return None
    with get_db() as conn:
        conn.execute("DELETE FROM uploaded_files WHERE id = ?", (file_id,))
    return existing
