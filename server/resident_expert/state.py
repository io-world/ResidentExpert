"""The state store: proposals, approvals, page status, settings, and the audit trail.

SQLite holds everything that is not wiki content. Page status lives here and
code stamps it into each page header, so an AI rewrite can never drop it.
"""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timezone
from typing import Any

# Proposal states.
HELD = "held"            # waiting in the holding tank for a second person
PUBLISHED = "published"  # live in the wiki
REJECTED = "rejected"
WITHDRAWN = "withdrawn"

DEFAULT_SETTINGS: dict[str, Any] = {
    # The master switch. Off means nothing waits for a second person.
    "review_before_publishing": True,
    # cautious | balanced | flexible. Only used when the switch is on.
    "review_level": "balanced",
    "critical_types": ["procedure", "decision"],
    "watch_words": [],
    "max_pages_touched": 5,
    "rubric_prompt": (
        "Rate how much this change matters to the business unit. High: it changes "
        "customer-facing commitments, money, contractual terms, safety or compliance. "
        "Medium: it changes how people on the team do their work. Low: notes, context "
        "and background that nobody acts on directly."
    ),
}

_SCHEMA = """
CREATE TABLE IF NOT EXISTS proposals (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    proposer_id TEXT NOT NULL,
    proposer_name TEXT NOT NULL,
    title TEXT NOT NULL,
    source_path TEXT NOT NULL,
    source_text TEXT NOT NULL,
    status TEXT NOT NULL,
    changes TEXT NOT NULL,
    base_texts TEXT NOT NULL,
    rules_fired TEXT NOT NULL,
    rating TEXT,
    rating_reason TEXT,
    decision TEXT,
    decided_by_id TEXT,
    decided_by_name TEXT,
    decision_reason TEXT,
    commit_id TEXT,
    changed_since_review INTEGER NOT NULL DEFAULT 0,
    created_at TEXT NOT NULL,
    decided_at TEXT
);
CREATE TABLE IF NOT EXISTS page_status (
    page_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    unverified_by TEXT NOT NULL DEFAULT '[]',
    last_verified_by TEXT,
    last_verified_at TEXT
);
CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    actor_id TEXT NOT NULL,
    actor_name TEXT NOT NULL,
    action TEXT NOT NULL,
    detail TEXT NOT NULL
);
"""


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class State:
    def __init__(self, db_path: str):
        self._db = sqlite3.connect(db_path, check_same_thread=False)
        self._db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._db.executescript(_SCHEMA)
            self._db.commit()

    # -- settings ------------------------------------------------------

    def get_setting(self, key: str) -> Any:
        with self._lock:
            row = self._db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return json.loads(row["value"]) if row else DEFAULT_SETTINGS[key]

    def all_settings(self) -> dict[str, Any]:
        return {key: self.get_setting(key) for key in DEFAULT_SETTINGS}

    def set_setting(self, key: str, value: Any) -> None:
        if key not in DEFAULT_SETTINGS:
            raise KeyError(f"unknown setting: {key}")
        with self._lock:
            self._db.execute(
                "INSERT INTO settings(key, value) VALUES(?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                (key, json.dumps(value)),
            )
            self._db.commit()

    # -- audit ---------------------------------------------------------

    def audit(self, actor_id: str, actor_name: str, action: str, detail: dict[str, Any]) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO audit(at, actor_id, actor_name, action, detail) VALUES(?,?,?,?,?)",
                (now(), actor_id, actor_name, action, json.dumps(detail)),
            )
            self._db.commit()

    def audit_trail(self, limit: int = 50) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM audit ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{**dict(r), "detail": json.loads(r["detail"])} for r in rows]

    # -- proposals -----------------------------------------------------

    def add_proposal(self, **fields: Any) -> int:
        fields = dict(fields)
        for key in ("changes", "base_texts", "rules_fired"):
            fields[key] = json.dumps(fields[key])
        fields["created_at"] = now()
        columns = ", ".join(fields)
        marks = ", ".join("?" for _ in fields)
        with self._lock:
            cursor = self._db.execute(
                f"INSERT INTO proposals({columns}) VALUES({marks})", tuple(fields.values())
            )
            self._db.commit()
            return int(cursor.lastrowid)

    def update_proposal(self, proposal_id: int, **fields: Any) -> None:
        fields = dict(fields)
        for key in ("changes", "base_texts", "rules_fired"):
            if key in fields:
                fields[key] = json.dumps(fields[key])
        sets = ", ".join(f"{k}=?" for k in fields)
        with self._lock:
            self._db.execute(
                f"UPDATE proposals SET {sets} WHERE id=?", (*fields.values(), proposal_id)
            )
            self._db.commit()

    @staticmethod
    def _proposal(row: sqlite3.Row) -> dict[str, Any]:
        data = dict(row)
        for key in ("changes", "base_texts", "rules_fired"):
            data[key] = json.loads(data[key])
        data["changed_since_review"] = bool(data["changed_since_review"])
        return data

    def get_proposal(self, proposal_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM proposals WHERE id=?", (proposal_id,)
            ).fetchone()
        return self._proposal(row) if row else None

    def proposals_by_status(self, status: str) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM proposals WHERE status=? ORDER BY id", (status,)
            ).fetchall()
        return [self._proposal(r) for r in rows]

    # -- page status ---------------------------------------------------

    def page_status(self, page_id: str) -> dict[str, Any]:
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM page_status WHERE page_id=?", (page_id,)
            ).fetchone()
        if not row:
            return {"status": "unverified", "unverified_by": [], "last_verified_by": None,
                    "last_verified_at": None}
        data = dict(row)
        data["unverified_by"] = json.loads(data["unverified_by"])
        return data

    def _save_page_status(self, page_id: str, data: dict[str, Any]) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO page_status(page_id, status, unverified_by, last_verified_by, "
                "last_verified_at) VALUES(?,?,?,?,?) ON CONFLICT(page_id) DO UPDATE SET "
                "status=excluded.status, unverified_by=excluded.unverified_by, "
                "last_verified_by=excluded.last_verified_by, "
                "last_verified_at=excluded.last_verified_at",
                (page_id, data["status"], json.dumps(data["unverified_by"]),
                 data["last_verified_by"], data["last_verified_at"]),
            )
            self._db.commit()

    def mark_unverified(self, page_id: str, changed_by_id: str) -> None:
        """A change went live without a second person. The page stays unverified
        until someone other than the people who changed it verifies it."""
        data = self.page_status(page_id)
        people = set(data["unverified_by"]) | {changed_by_id}
        data.update(status="unverified", unverified_by=sorted(people))
        self._save_page_status(page_id, data)

    def mark_verified(self, page_id: str, verifier_name: str) -> None:
        data = self.page_status(page_id)
        data.update(status="verified", unverified_by=[], last_verified_by=verifier_name,
                    last_verified_at=now())
        self._save_page_status(page_id, data)

    def approved_change(self, page_id: str, approver_name: str) -> None:
        """A reviewed change was published. If nothing unverified was already on
        the page, it is verified; otherwise the earlier unverified change still
        needs its own check, so the page stays unverified."""
        data = self.page_status(page_id)
        if data["unverified_by"]:
            return
        self.mark_verified(page_id, approver_name)
