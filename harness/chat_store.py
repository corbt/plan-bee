"""Persistent offline chat storage with SQLite FTS5 search.

Stores chats, visible Q&A turns, and full LLM tool-call state in a single
ExFAT-safe SQLite file (<kit>/data/chats.sqlite, falling back to
~/.plan-bee/chats.sqlite if the drive is mounted read-only).
"""

from __future__ import annotations

import json
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

_ID_RE = re.compile(r"^[A-Za-z0-9_-]{8,64}$")


def valid_id(chat_id: str) -> bool:
    return isinstance(chat_id, str) and bool(_ID_RE.fullmatch(chat_id))


def _make_title(question: str) -> str:
    text = " ".join((question or "").split()).strip()
    if len(text) <= 72:
        return text or "New chat"
    cut = text[:71].rsplit(" ", 1)[0]
    return (cut if len(cut) >= 30 else text[:71]) + "…"


class ChatStore:
    def __init__(self, kit_root: Path):
        self._lock = threading.Lock()
        self.path = self._pick_path(kit_root)
        self._init_db()

    @staticmethod
    def _pick_path(kit_root: Path) -> Path:
        candidates = [
            kit_root / "data" / "chats.sqlite",
            Path.home() / ".plan-bee" / "chats.sqlite",
        ]
        for candidate in candidates:
            try:
                candidate.parent.mkdir(parents=True, exist_ok=True)
                probe = candidate.parent / ".write-test"
                probe.write_bytes(b"")
                probe.unlink(missing_ok=True)
                return candidate
            except OSError:
                continue
        return candidates[-1]

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(str(self.path), timeout=15)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        # Single-file rollback journal avoids -wal/-shm mmap quirks on ExFAT USB drives.
        con.execute("PRAGMA journal_mode = DELETE")
        con.execute("PRAGMA synchronous = NORMAL")
        return con

    def _init_db(self) -> None:
        with self._lock, self._connect() as con:
            con.executescript(
                """
                CREATE TABLE IF NOT EXISTS chats (
                    id TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    model TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS turns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    chat_id TEXT NOT NULL REFERENCES chats(id) ON DELETE CASCADE,
                    seq INTEGER NOT NULL,
                    question TEXT NOT NULL,
                    selection_json TEXT NOT NULL DEFAULT '',
                    answer TEXT NOT NULL,
                    sources_json TEXT NOT NULL DEFAULT '[]',
                    model TEXT NOT NULL DEFAULT '',
                    model_label TEXT NOT NULL DEFAULT '',
                    elapsed_s REAL NOT NULL DEFAULT 0,
                    created_at INTEGER NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_turns_chat_seq ON turns(chat_id, seq);
                CREATE TABLE IF NOT EXISTS chat_state (
                    chat_id TEXT PRIMARY KEY REFERENCES chats(id) ON DELETE CASCADE,
                    messages_json TEXT NOT NULL,
                    read_urls_json TEXT NOT NULL DEFAULT '[]',
                    seen_urls_json TEXT NOT NULL DEFAULT '[]'
                );
                CREATE VIRTUAL TABLE IF NOT EXISTS turns_fts USING fts5(
                    chat_id UNINDEXED,
                    title,
                    question,
                    answer
                );
                """
            )

    def load_state(self, chat_id: str) -> dict | None:
        if not valid_id(chat_id):
            return None
        with self._lock, self._connect() as con:
            row = con.execute(
                "SELECT messages_json, read_urls_json, seen_urls_json FROM chat_state WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
            if not row:
                return None
            turns = con.execute(
                "SELECT question, answer FROM turns WHERE chat_id = ? ORDER BY seq",
                (chat_id,),
            ).fetchall()
        visible = []
        for t in turns:
            visible.append(("user", t["question"]))
            visible.append(("assistant", t["answer"]))
        try:
            return {
                "messages": json.loads(row["messages_json"]),
                "visible_turns": visible,
                "read_urls": set(json.loads(row["read_urls_json"])),
                "seen_urls": set(json.loads(row["seen_urls_json"])),
            }
        except (ValueError, TypeError):
            return None

    def save_turn(
        self,
        chat_id: str,
        *,
        question: str,
        selection: dict | None,
        answer: str,
        sources: list[list[str]],
        model: str,
        model_label: str,
        elapsed_s: float,
        messages: list[dict],
        read_urls: set[str],
        seen_urls: set[str],
    ) -> str:
        now = int(time.time() * 1000)
        with self._lock, self._connect() as con:
            existing = con.execute(
                "SELECT title FROM chats WHERE id = ?", (chat_id,)
            ).fetchone()
            if existing:
                title = existing["title"]
                con.execute(
                    "UPDATE chats SET model = ?, updated_at = ? WHERE id = ?",
                    (model, now, chat_id),
                )
            else:
                title = _make_title(question)
                con.execute(
                    "INSERT INTO chats(id, title, model, created_at, updated_at) VALUES (?, ?, ?, ?, ?)",
                    (chat_id, title, model, now, now),
                )
            seq_row = con.execute(
                "SELECT COALESCE(MAX(seq), 0) AS m FROM turns WHERE chat_id = ?",
                (chat_id,),
            ).fetchone()
            seq = int(seq_row["m"]) + 1
            con.execute(
                """INSERT INTO turns(
                       chat_id, seq, question, selection_json, answer, sources_json,
                       model, model_label, elapsed_s, created_at
                   ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    chat_id,
                    seq,
                    question,
                    json.dumps(selection, ensure_ascii=False) if selection else "",
                    answer,
                    json.dumps(sources, ensure_ascii=False),
                    model,
                    model_label,
                    round(float(elapsed_s), 1),
                    now,
                ),
            )
            con.execute(
                """INSERT INTO chat_state(chat_id, messages_json, read_urls_json, seen_urls_json)
                   VALUES (?, ?, ?, ?)
                   ON CONFLICT(chat_id) DO UPDATE SET
                       messages_json = excluded.messages_json,
                       read_urls_json = excluded.read_urls_json,
                       seen_urls_json = excluded.seen_urls_json""",
                (
                    chat_id,
                    json.dumps(messages, ensure_ascii=False),
                    json.dumps(sorted(read_urls), ensure_ascii=False),
                    json.dumps(sorted(seen_urls), ensure_ascii=False),
                ),
            )
            con.execute(
                "INSERT INTO turns_fts(chat_id, title, question, answer) VALUES (?, ?, ?, ?)",
                (chat_id, title, question, answer),
            )
        return title

    def list_chats(self, query: str = "", limit: int = 50) -> list[dict]:
        q = (query or "").strip()
        limit = max(1, min(int(limit or 50), 100))
        with self._lock, self._connect() as con:
            if not q:
                rows = con.execute(
                    """SELECT c.id, c.title, c.model, c.created_at, c.updated_at,
                              COUNT(t.id) AS turn_count,
                              (SELECT answer FROM turns WHERE chat_id = c.id ORDER BY seq DESC LIMIT 1) AS last_answer
                       FROM chats c
                       LEFT JOIN turns t ON t.chat_id = c.id
                       GROUP BY c.id
                       ORDER BY c.updated_at DESC
                       LIMIT ?""",
                    (limit,),
                ).fetchall()
                return [
                    {
                        "id": r["id"],
                        "title": r["title"],
                        "model": r["model"],
                        "created_at": r["created_at"],
                        "updated_at": r["updated_at"],
                        "turn_count": r["turn_count"],
                        "snippet": self._clean_preview(r["last_answer"] or ""),
                    }
                    for r in rows
                ]
            # Full-text search via FTS5 prefix queries, with LIKE fallback for punctuation/substrings.
            terms = re.findall(r"[A-Za-z0-9]+", q)
            fts_rows = []
            if terms:
                fts_expr = " AND ".join(f'"{t}"*' for t in terms[:8])
                try:
                    fts_rows = con.execute(
                        """SELECT f.chat_id,
                                  snippet(turns_fts, 2, '', '', ' … ', 20) AS q_snip,
                                  snippet(turns_fts, 3, '', '', ' … ', 26) AS a_snip,
                                  bm25(turns_fts, 4.0, 2.0, 1.0) AS rank
                           FROM turns_fts f
                           WHERE turns_fts MATCH ?
                           ORDER BY rank
                           LIMIT ?""",
                        (fts_expr, limit * 4),
                    ).fetchall()
                except sqlite3.OperationalError:
                    fts_rows = []
            best_by_chat: dict[str, str] = {}
            ordered_ids: list[str] = []
            for r in fts_rows:
                cid = r["chat_id"]
                if cid not in best_by_chat:
                    snip = (r["a_snip"] or r["q_snip"] or "").strip()
                    best_by_chat[cid] = self._clean_preview(snip)
                    ordered_ids.append(cid)
            if not ordered_ids:
                like = f"%{q}%"
                fallback = con.execute(
                    """SELECT DISTINCT c.id,
                              (SELECT answer FROM turns WHERE chat_id = c.id
                               AND (question LIKE ? OR answer LIKE ?) ORDER BY seq DESC LIMIT 1) AS matched
                       FROM chats c
                       LEFT JOIN turns t ON t.chat_id = c.id
                       WHERE c.title LIKE ? OR t.question LIKE ? OR t.answer LIKE ?
                       ORDER BY c.updated_at DESC
                       LIMIT ?""",
                    (like, like, like, like, like, limit),
                ).fetchall()
                for r in fallback:
                    ordered_ids.append(r["id"])
                    best_by_chat[r["id"]] = self._clean_preview(r["matched"] or "")
            if not ordered_ids:
                return []
            placeholders = ",".join("?" for _ in ordered_ids[:limit])
            meta_rows = con.execute(
                f"""SELECT c.id, c.title, c.model, c.created_at, c.updated_at,
                           COUNT(t.id) AS turn_count
                    FROM chats c
                    LEFT JOIN turns t ON t.chat_id = c.id
                    WHERE c.id IN ({placeholders})
                    GROUP BY c.id""",
                ordered_ids[:limit],
            ).fetchall()
            meta = {r["id"]: r for r in meta_rows}
            out = []
            for cid in ordered_ids[:limit]:
                r = meta.get(cid)
                if not r:
                    continue
                out.append(
                    {
                        "id": r["id"],
                        "title": r["title"],
                        "model": r["model"],
                        "created_at": r["created_at"],
                        "updated_at": r["updated_at"],
                        "turn_count": r["turn_count"],
                        "snippet": best_by_chat.get(cid, ""),
                    }
                )
            return out

    def get_chat(self, chat_id: str) -> dict | None:
        if not valid_id(chat_id):
            return None
        with self._lock, self._connect() as con:
            chat = con.execute(
                "SELECT id, title, model, created_at, updated_at FROM chats WHERE id = ?",
                (chat_id,),
            ).fetchone()
            if not chat:
                return None
            rows = con.execute(
                """SELECT seq, question, selection_json, answer, sources_json,
                          model, model_label, elapsed_s, created_at
                   FROM turns WHERE chat_id = ? ORDER BY seq""",
                (chat_id,),
            ).fetchall()
        turns = []
        for r in rows:
            try:
                sel = json.loads(r["selection_json"]) if r["selection_json"] else None
            except ValueError:
                sel = None
            try:
                srcs = json.loads(r["sources_json"]) if r["sources_json"] else []
            except ValueError:
                srcs = []
            turns.append(
                {
                    "seq": r["seq"],
                    "question": r["question"],
                    "selection": sel,
                    "answer": r["answer"],
                    "sources": srcs,
                    "model": r["model"],
                    "model_label": r["model_label"],
                    "elapsed_s": r["elapsed_s"],
                    "created_at": r["created_at"],
                }
            )
        return {
            "id": chat["id"],
            "title": chat["title"],
            "model": chat["model"],
            "created_at": chat["created_at"],
            "updated_at": chat["updated_at"],
            "turns": turns,
        }

    def rename_chat(self, chat_id: str, title: str) -> bool:
        if not valid_id(chat_id):
            return False
        clean = " ".join((title or "").split()).strip()[:120]
        if not clean:
            return False
        with self._lock, self._connect() as con:
            cur = con.execute(
                "UPDATE chats SET title = ? WHERE id = ?", (clean, chat_id)
            )
            if cur.rowcount == 0:
                return False
            con.execute(
                "UPDATE turns_fts SET title = ? WHERE chat_id = ?", (clean, chat_id)
            )
            return True

    def delete_chat(self, chat_id: str) -> bool:
        if not valid_id(chat_id):
            return False
        with self._lock, self._connect() as con:
            con.execute("DELETE FROM turns_fts WHERE chat_id = ?", (chat_id,))
            cur = con.execute("DELETE FROM chats WHERE id = ?", (chat_id,))
            return cur.rowcount > 0

    def clear_all(self) -> None:
        with self._lock, self._connect() as con:
            con.execute("DELETE FROM turns_fts")
            con.execute("DELETE FROM chat_state")
            con.execute("DELETE FROM turns")
            con.execute("DELETE FROM chats")

    @staticmethod
    def _clean_preview(text: str) -> str:
        plain = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", text)
        plain = re.sub(r"[#*_`>]+", " ", plain)
        plain = " ".join(plain.split())
        return plain if len(plain) <= 140 else plain[:139].rsplit(" ", 1)[0] + "…"
