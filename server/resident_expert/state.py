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
    # Lint. Quick lint runs after each publish. Deep lint runs on this schedule:
    # off | daily | weekly | monthly. An approver or admin can also run it by hand.
    "quick_lint": True,
    "deep_lint_schedule": "weekly",
    # Deep lint flags a page not updated for this many days. 0 switches the check off.
    "stale_after_days": 180,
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
-- One row each time the server runs a skill by itself: ingest today, lint once it is built.
CREATE TABLE IF NOT EXISTS skill_runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    skill TEXT NOT NULL,
    mode TEXT NOT NULL,
    started_by TEXT NOT NULL,
    reason TEXT NOT NULL,
    subject TEXT NOT NULL,
    model TEXT NOT NULL,
    ok INTEGER NOT NULL,
    outcome TEXT NOT NULL,
    duration_ms INTEGER NOT NULL
);
-- One row per call to the AI model, with the tokens the provider reported.
CREATE TABLE IF NOT EXISTS token_usage (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    at TEXT NOT NULL,
    purpose TEXT NOT NULL,
    model TEXT NOT NULL,
    input_tokens INTEGER NOT NULL,
    output_tokens INTEGER NOT NULL
);
-- What lint found. A finding stays open until a later run no longer sees it,
-- or an approver dismisses it.
CREATE TABLE IF NOT EXISTS lint_findings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fingerprint TEXT NOT NULL UNIQUE,
    kind TEXT NOT NULL,
    page_path TEXT NOT NULL,
    message TEXT NOT NULL,
    source TEXT NOT NULL,
    status TEXT NOT NULL,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL,
    closed_at TEXT,
    closed_by TEXT,
    closed_reason TEXT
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

    # -- skill runs ----------------------------------------------------

    def add_skill_run(self, *, skill: str, mode: str, started_by: str, reason: str, subject: str,
                      model: str, ok: bool, outcome: str, duration_ms: int) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO skill_runs(at, skill, mode, started_by, reason, subject, model, ok, "
                "outcome, duration_ms) VALUES(?,?,?,?,?,?,?,?,?,?)",
                (now(), skill, mode, started_by, reason, subject, model, int(ok), outcome,
                 duration_ms),
            )
            self._db.commit()

    def skill_runs(self, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM skill_runs ORDER BY id DESC LIMIT ?", (limit,)
            ).fetchall()
        return [{**dict(r), "ok": bool(r["ok"])} for r in rows]

    def last_skill_run(self, skill: str, mode: str) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM skill_runs WHERE skill=? AND mode=? ORDER BY id DESC LIMIT 1",
                (skill, mode),
            ).fetchone()
        return {**dict(row), "ok": bool(row["ok"])} if row else None

    # -- token usage ---------------------------------------------------

    def add_token_usage(self, purpose: str, model: str, input_tokens: int,
                        output_tokens: int) -> None:
        with self._lock:
            self._db.execute(
                "INSERT INTO token_usage(at, purpose, model, input_tokens, output_tokens) "
                "VALUES(?,?,?,?,?)", (now(), purpose, model, input_tokens, output_tokens))
            self._db.commit()

    def token_totals(self, since: str = "") -> dict[str, int]:
        """Calls and tokens since a moment (an ISO time). Empty means all time."""
        with self._lock:
            row = self._db.execute(
                "SELECT COUNT(*) AS calls, COALESCE(SUM(input_tokens),0) AS input_tokens, "
                "COALESCE(SUM(output_tokens),0) AS output_tokens FROM token_usage WHERE at >= ?",
                (since,)).fetchone()
        return dict(row)

    def token_groups(self, column: str, since: str = "") -> list[dict[str, Any]]:
        """Totals grouped by purpose, model, or day."""
        expr = {"purpose": "purpose", "model": "model", "day": "substr(at, 1, 10)"}[column]
        with self._lock:
            rows = self._db.execute(
                f"SELECT {expr} AS name, COUNT(*) AS calls, SUM(input_tokens) AS input_tokens, "
                f"SUM(output_tokens) AS output_tokens FROM token_usage WHERE at >= ? "
                f"GROUP BY {expr} ORDER BY name", (since,)).fetchall()
        return [dict(r) for r in rows]

    def count_proposals(self) -> dict[str, int]:
        with self._lock:
            rows = self._db.execute(
                "SELECT status, COUNT(*) AS n FROM proposals GROUP BY status").fetchall()
        return {r["status"]: r["n"] for r in rows}

    # -- lint findings -------------------------------------------------

    def sync_findings(self, found: list[dict[str, str]], kinds: tuple[str, ...],
                      scope: set[str] | None) -> dict[str, int]:
        """Record what a lint run found, and close what it no longer finds.

        Only findings of the kinds this run checked, on the pages it looked at,
        can be closed by it. A dismissed finding stays dismissed.
        """
        stamp = now()
        new = fixed = 0
        seen = {f["fingerprint"] for f in found}
        with self._lock:
            for finding in found:
                row = self._db.execute(
                    "SELECT id, status FROM lint_findings WHERE fingerprint=?",
                    (finding["fingerprint"],),
                ).fetchone()
                if row is None:
                    self._db.execute(
                        "INSERT INTO lint_findings(fingerprint, kind, page_path, message, source, "
                        "status, first_seen, last_seen) VALUES(?,?,?,?,?,'open',?,?)",
                        (finding["fingerprint"], finding["kind"], finding["path"],
                         finding["message"], finding["source"], stamp, stamp),
                    )
                    new += 1
                elif row["status"] == "open":
                    self._db.execute(
                        "UPDATE lint_findings SET last_seen=?, message=? WHERE id=?",
                        (stamp, finding["message"], row["id"]),
                    )
                elif row["status"] == "fixed":  # it came back
                    self._db.execute(
                        "UPDATE lint_findings SET status='open', last_seen=?, message=?, "
                        "closed_at=NULL, closed_by=NULL, closed_reason=NULL WHERE id=?",
                        (stamp, finding["message"], row["id"]),
                    )
                    new += 1
            for row in self._db.execute(
                    "SELECT id, fingerprint, kind, page_path FROM lint_findings WHERE status='open'"
            ).fetchall():
                in_scope = scope is None or row["page_path"] in scope
                if row["kind"] in kinds and in_scope and row["fingerprint"] not in seen:
                    self._db.execute(
                        "UPDATE lint_findings SET status='fixed', closed_at=?, closed_by='lint', "
                        "closed_reason='No longer found.' WHERE id=?", (stamp, row["id"]),
                    )
                    fixed += 1
            still_open = self._db.execute(
                "SELECT COUNT(*) FROM lint_findings WHERE status='open'").fetchone()[0]
            self._db.commit()
        return {"new": new, "fixed": fixed, "open": still_open}

    def open_findings(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._db.execute(
                "SELECT * FROM lint_findings WHERE status='open' ORDER BY kind, page_path, id"
            ).fetchall()
        return [dict(r) for r in rows]

    def get_finding(self, finding_id: int) -> dict[str, Any] | None:
        with self._lock:
            row = self._db.execute(
                "SELECT * FROM lint_findings WHERE id=?", (finding_id,)).fetchone()
        return dict(row) if row else None

    def dismiss_finding(self, finding_id: int, by: str, reason: str) -> None:
        with self._lock:
            self._db.execute(
                "UPDATE lint_findings SET status='dismissed', closed_at=?, closed_by=?, "
                "closed_reason=? WHERE id=?", (now(), by, reason, finding_id),
            )
            self._db.commit()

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
