"""The governed loop: propose, check, rate, hold or publish, review, verify.

This is the core of ResidentExpert and has no dependency on how callers reach
it. The MCP tools in server.py are a thin layer over these methods, and every
method checks the caller's role itself.
"""

from __future__ import annotations

import os
import threading
import time
from datetime import date, datetime, timedelta, timezone
from typing import Any

from . import lint, rules
from .auth import ADMIN, APPROVER, CONTRIBUTOR, READER, Caller, PermissionDenied
from .model import Model
from .pages import UNVERIFIED, Page, new_page_id, page_path, slugify
from .state import HELD, PUBLISHED, REJECTED, WITHDRAWN, State, now

# The words people and AI clients see for a proposal. The store keeps its own values (held,
# published); only these words leave the server. A proposal is waiting or live; whether a
# second person has checked a live page is the separate verified or unverified label.
PROPOSAL_WORDS = {HELD: "waiting", PUBLISHED: "live", REJECTED: "rejected", WITHDRAWN: "withdrawn"}
from .wiki_repo import WikiRepo

REVIEW_LEVELS = ("cautious", "balanced", "flexible")
# How often deep lint runs by itself. "off" leaves it to the Run now button.
LINT_SCHEDULES = {"off": None, "daily": timedelta(days=1), "weekly": timedelta(days=7),
                  "monthly": timedelta(days=30)}
# The most page text sent to the model in one lint run, to keep the cost bounded.
LINT_MODEL_PAGE_LIMIT = 60


class NotAllowed(Exception):
    """The action breaks a rule of the governed loop, such as the two-person rule."""


class WikiService:
    def __init__(self, repo: WikiRepo, state: State, model: Model):
        self.repo = repo
        self.state = state
        self.model = model
        # A model that reports its token use gets told where to send the numbers.
        if hasattr(model, "on_usage"):
            model.on_usage = self.state.add_token_usage
        # Processing: one change at a time, each against the wiki as it stands.
        self._processing = threading.Lock()

    # ------------------------------------------------------------------
    # Reading
    # ------------------------------------------------------------------

    def whoami(self, caller: Caller) -> dict[str, Any]:
        return {
            "name": caller.name,
            "roles": sorted(caller.roles),
            "can_read": caller.has(READER),
            "can_propose": caller.has(CONTRIBUTOR),
            "can_approve": caller.has(APPROVER),
            "can_direct_publish": caller.can_direct_publish,
            "is_admin": caller.has(ADMIN),
        }

    def _page_summary(self, page: Page) -> dict[str, Any]:
        status = self.state.page_status(page.id)
        return {
            "path": page.path,
            "id": page.id,
            "title": page.title,
            "type": page.type,
            "description": page.description,
            "topics": page.topics,
            "status": status["status"],
            "critical": page.critical,
        }

    def wiki_index(self, caller: Caller) -> dict[str, Any]:
        caller.require(READER)
        pages = self.repo.list_pages()
        folders = {}
        for page_type, folder in self.repo.page_types.items():
            in_folder = [p for p in pages if p.path.startswith(f"wiki/{folder}/")]
            folders[folder] = {"page_type": page_type, "pages": len(in_folder)}
        return {"folders": folders, "total_pages": len(pages)}

    def list_pages(self, caller: Caller, page_type: str = "", verified_only: bool = False
                   ) -> list[dict[str, Any]]:
        caller.require(READER)
        result = []
        for page in self.repo.list_pages():
            summary = self._page_summary(page)
            if page_type and page.type != page_type:
                continue
            if verified_only and summary["status"] != "verified":
                continue
            result.append(summary)
        return result

    def read_page(self, caller: Caller, path: str, verified_only: bool = False) -> dict[str, Any]:
        caller.require(READER)
        if not path.startswith("wiki/") or not self.repo.exists(path):
            raise NotAllowed(f"No page at {path}.")
        page = self.repo.read_page(path)
        status = self.state.page_status(page.id)
        if verified_only and status["status"] != "verified":
            return {"path": path, "withheld": True,
                    "reason": "This page is unverified and you asked for verified pages only."}
        return {
            **self._page_summary(page),
            "aliases": page.aliases,
            "sources": page.sources,
            "last_verified_by": status["last_verified_by"],
            "last_verified_at": status["last_verified_at"],
            "updated": page.updated,
            "body": page.body,
        }

    # ------------------------------------------------------------------
    # Ingest (runs behind propose; users never call it directly)
    # ------------------------------------------------------------------

    def _index_for_model(self) -> str:
        lines = []
        for page in self.repo.list_pages():
            aliases = f" (also: {', '.join(page.aliases)})" if page.aliases else ""
            lines.append(f"- id={page.id} [{page.type}] {page.title}{aliases}: {page.description}")
        return "\n".join(lines) or "(the wiki has no pages yet)"

    def _ingest(self, title: str, source: str, started_by: str = "",
                reason: str = "") -> list[dict[str, Any]]:
        """Run ingest and write the run to the run log, whether it worked or not."""
        started = time.monotonic()
        try:
            changes = self._draft_changes(title, source)
        except Exception as error:
            self._log_ingest(title, started_by, reason, started, ok=False,
                             outcome=f"Failed: {error}")
            raise
        made = sum(1 for c in changes if c["action"] == "create")
        outcome = (f"Drafted {made} new and {len(changes) - made} updated page(s)."
                   if changes else "No page changes.")
        self._log_ingest(title, started_by, reason, started, ok=True, outcome=outcome)
        return changes

    def _log_ingest(self, title: str, started_by: str, reason: str, started: float, *,
                    ok: bool, outcome: str) -> None:
        self.state.add_skill_run(
            skill="ingest", mode="", started_by=started_by, reason=reason, subject=title,
            model=str(getattr(self.model, "label", type(self.model).__name__)),
            ok=ok, outcome=outcome[:300],
            duration_ms=int((time.monotonic() - started) * 1000),
        )

    def _draft_changes(self, title: str, source: str) -> list[dict[str, Any]]:
        """Ask the model for page changes and turn its answer into checked changes."""
        index = self._index_for_model()
        by_id = {p.id: p for p in self.repo.list_pages()}
        related_ids = [i for i in self.model.pick_pages(index, source) if i in by_id]
        related = [{"id": i, "path": by_id[i].path, "text": self.repo.read_text(by_id[i].path)}
                   for i in related_ids]
        schema = self.repo.read_text("schema.md")
        raw_changes = self.model.ingest(schema, index, related, title, source)

        changes: list[dict[str, Any]] = []
        for raw in raw_changes:
            page_type = raw.get("type") if raw.get("type") in self.repo.page_types else "concept"
            page_title = str(raw.get("title") or title).strip()
            existing = by_id.get(str(raw.get("page_id") or ""))
            if existing is None:
                # A "create" that lands on an existing file is really an update.
                candidate = page_path(page_type, page_title, self.repo.page_types)
                if self.repo.exists(candidate):
                    existing = self.repo.read_page(candidate)
            change = {
                "action": "update" if existing else "create",
                "page_id": existing.id if existing else new_page_id(),
                "type": page_type,
                "title": page_title,
                "description": str(raw.get("description") or "").strip(),
                "topics": [str(t) for t in raw.get("topics") or []],
                "aliases": [str(a) for a in raw.get("aliases") or []],
                "body": str(raw.get("body") or "").strip(),
                "old_text": "",
                "old_body": "",
                "old_path": "",
            }
            if existing:
                change["old_text"] = self.repo.read_text(existing.path)
                change["old_body"] = existing.body
                change["old_path"] = existing.path
                # A page keeps its file unless its type changed, which moves it.
                change["path"] = (existing.path if existing.type == page_type
                                  else page_path(page_type, page_title, self.repo.page_types))
            else:
                change["path"] = page_path(page_type, page_title, self.repo.page_types)
            changes.append(change)
        return changes

    # ------------------------------------------------------------------
    # Propose
    # ------------------------------------------------------------------

    def propose(self, caller: Caller, title: str, source_text: str) -> dict[str, Any]:
        caller.require(CONTRIBUTOR)
        title = title.strip()
        if not title or not source_text.strip():
            raise NotAllowed("A proposal needs a title and some source text.")

        with self._processing:
            settings = self.state.all_settings()
            scan_hits = rules.instruction_scan(source_text)
            changes = self._ingest(title, source_text, caller.name, "A proposal")
            if not changes:
                return {"status": "nothing_to_change",
                        "message": "The source did not lead to any page changes."}
            for change in changes:
                scan_hits += rules.instruction_scan(change["body"])
            fired = rules.evaluate(changes, settings)
            fired += [f"instruction scan: {hit}" for hit in dict.fromkeys(scan_hits)]

            rating, reason = None, None
            only_scan_or_none = all(f.startswith("instruction scan") for f in fired)
            if only_scan_or_none:
                try:
                    rating, reason = self.model.rate(settings["rubric_prompt"], changes)
                except Exception as error:  # fail closed
                    fired.append(f"rating failed: {error}")

            hold, why = self._gate(caller, settings, fired, rating)
            source_path = f"raw/documents/{date.today().isoformat()}--{slugify(title)}.md"
            proposal_id = self.state.add_proposal(
                proposer_id=caller.user_id, proposer_name=caller.name, title=title,
                source_path=source_path, source_text=source_text,
                status=HELD if hold else PUBLISHED, changes=changes,
                base_texts={c["path"]: c["old_text"] for c in changes},
                rules_fired=fired, rating=rating, rating_reason=reason,
            )
            self.state.audit(caller.user_id, caller.name, "propose",
                             {"proposal": proposal_id, "title": title, "held": hold, "why": why})
            if not hold:
                self._apply(proposal_id, approver=None)

        return {
            "proposal_id": proposal_id,
            "status": "waiting" if hold else "live_unverified",
            "why": why,
            "pages": [{"path": c["path"], "action": c["action"]} for c in changes],
            "updates_existing_pages": [c["path"] for c in changes if c["action"] == "update"],
            "rules_fired": fired,
            "rating": rating,
            "rating_reason": reason,
        }

    def _gate(self, caller: Caller, settings: dict[str, Any], fired: list[str],
              rating: str | None) -> tuple[bool, str]:
        """Decide whether a change is held for a second person, and say why."""
        if not settings["review_before_publishing"]:
            return False, "Review before publishing is off, so nothing waits. It is live and unverified."

        always_held = [f for f in fired if f.startswith(
            ("critical page type", "instruction scan", "page type changed"))]
        if caller.can_direct_publish:
            if always_held:
                return True, "Waiting for a second person even though you can skip the wait: " + "; ".join(always_held)
            return False, ("Live without waiting, because you can skip the wait. It stays unverified "
                           "until another approver verifies it.")

        if fired:
            return True, "Waiting for a second person because of a rule: " + "; ".join(fired)
        level = settings["review_level"]
        if rules.held_by_review_level(rating or "high", level):
            return True, f"Rated {rating}, which waits for a second person at review level {level}."
        return False, (f"Rated {rating}, which goes live unverified at review level {level}. "
                       "An approver verifies it later.")

    # ------------------------------------------------------------------
    # Publishing
    # ------------------------------------------------------------------

    def _apply(self, proposal_id: int, approver: Caller | None) -> str:
        """Write a proposal's changes into the wiki and record one commit."""
        proposal = self.state.get_proposal(proposal_id)
        assert proposal is not None
        critical = set(self.state.get_setting("critical_types"))

        self.repo.write_text(proposal["source_path"], proposal["source_text"].strip() + "\n")
        for change in proposal["changes"]:
            sources = []
            if change["old_text"]:
                sources = Page.from_text(change["old_text"]).sources
            if proposal["source_path"] not in sources:
                sources.append(proposal["source_path"])

            page_id = change["page_id"]
            if approver is not None:
                self.state.approved_change(page_id, approver.name)
            else:
                self.state.mark_unverified(page_id, proposal["proposer_id"])
            status = self.state.page_status(page_id)

            if change["old_path"] and change["old_path"] != change["path"]:
                os.remove(os.path.join(self.repo.root, change["old_path"]))
            self.repo.write_page(Page(
                id=page_id, title=change["title"], type=change["type"],
                description=change["description"], topics=change["topics"],
                aliases=change["aliases"], sources=sources, status=status["status"],
                critical=change["type"] in critical,
                last_verified=self._verified_label(status), updated=date.today().isoformat(),
                body=change["body"], path=change["path"],
            ))

        who = f"approved by {approver.name}" if approver else "not reviewed"
        commit = self.repo.publish(
            f"{proposal['title']} (proposal {proposal_id})",
            f"\"{proposal['title']}\" proposed by {proposal['proposer_name']}, {who}",
        )
        self.state.update_proposal(proposal_id, status=PUBLISHED, commit_id=commit)
        if self.state.get_setting("quick_lint"):
            # A lint problem must never undo or block a publish that already happened.
            try:
                self._lint("quick", {c["path"] for c in proposal["changes"]},
                           started_by=(approver.name if approver else proposal["proposer_name"]),
                           reason=f"After publishing \"{proposal['title']}\"")
            except Exception:
                pass  # _lint has already written the failed run to the run log
        return commit

    @staticmethod
    def _verified_label(status: dict[str, Any]) -> str:
        if not status["last_verified_at"]:
            return ""
        return f"{status['last_verified_at'][:10]} by {status['last_verified_by']}"

    def _is_stale(self, proposal: dict[str, Any]) -> bool:
        """Has any page in this proposal changed since it was drafted?"""
        for path, base_text in proposal["base_texts"].items():
            current = self.repo.read_text(path) if self.repo.exists(path) else ""
            if current != base_text:
                return True
        return False

    def approval_list(self, caller: Caller) -> list[dict[str, Any]]:
        caller.require(APPROVER)
        items = []
        for p in self.state.proposals_by_status(HELD):
            items.append({
                "proposal_id": p["id"],
                "title": p["title"],
                "proposed_by": p["proposer_name"],
                "created_at": p["created_at"],
                "pages": len(p["changes"]),
                "rules_fired": p["rules_fired"],
                "rating": p["rating"],
                "going_stale": self._is_stale(p),
                "changed_since_review": p["changed_since_review"],
                "you_can_publish": p["proposer_id"] != caller.user_id,
            })
        return items

    def review(self, caller: Caller, proposal_id: int) -> dict[str, Any]:
        """The changes view: each page before and after, beside the source."""
        caller.require(APPROVER)
        proposal = self._held(proposal_id)
        return {
            "proposal_id": proposal_id,
            "title": proposal["title"],
            "proposed_by": proposal["proposer_name"],
            "source": proposal["source_text"],
            "rules_fired": proposal["rules_fired"],
            "rating": proposal["rating"],
            "rating_reason": proposal["rating_reason"],
            "changed_since_review": proposal["changed_since_review"],
            "changes": [{
                "path": c["path"], "action": c["action"], "type": c["type"], "title": c["title"],
                "before": c["old_body"], "after": c["body"],
            } for c in proposal["changes"]],
        }

    def _held(self, proposal_id: int) -> dict[str, Any]:
        proposal = self.state.get_proposal(proposal_id)
        if proposal is None or proposal["status"] != HELD:
            raise NotAllowed(f"Proposal {proposal_id} is not waiting to go live.")
        return proposal

    def publish(self, caller: Caller, proposal_id: int) -> dict[str, Any]:
        caller.require(APPROVER)
        with self._processing:
            proposal = self._held(proposal_id)
            if proposal["proposer_id"] == caller.user_id:
                raise NotAllowed("Two-person rule: you cannot publish your own proposal.")

            # Up-to-date check: an approval only counts for what was reviewed.
            if self._is_stale(proposal):
                fresh = self._ingest(proposal["title"], proposal["source_text"], caller.name,
                                     "Up-to-date check before publishing")
                same = (
                    [(c["path"], c["body"]) for c in fresh]
                    == [(c["path"], c["body"]) for c in proposal["changes"]]
                )
                self.state.update_proposal(
                    proposal_id, changes=fresh,
                    base_texts={c["path"]: c["old_text"] for c in fresh},
                    changed_since_review=0 if same else 1,
                )
                if not same:
                    self.state.audit(caller.user_id, caller.name, "publish_blocked_stale",
                                     {"proposal": proposal_id})
                    return {"proposal_id": proposal_id, "status": "changed_since_your_review",
                            "message": "Pages changed after this was drafted, and the redrafted "
                                       "change is different. Review it again before publishing."}

            self.state.update_proposal(
                proposal_id, decision="published", decided_by_id=caller.user_id,
                decided_by_name=caller.name, decided_at=now(), changed_since_review=0,
            )
            commit = self._apply(proposal_id, approver=caller)
            self.state.audit(caller.user_id, caller.name, "publish",
                             {"proposal": proposal_id, "commit": commit})
        return {"proposal_id": proposal_id, "status": "live_verified", "commit": commit}

    def reject(self, caller: Caller, proposal_id: int, reason: str) -> dict[str, Any]:
        caller.require(APPROVER)
        if not reason.strip():
            raise NotAllowed("A rejection needs a reason.")
        with self._processing:
            self._held(proposal_id)
            self.state.update_proposal(
                proposal_id, status=REJECTED, decision="rejected", decided_by_id=caller.user_id,
                decided_by_name=caller.name, decision_reason=reason, decided_at=now(),
            )
            self.state.audit(caller.user_id, caller.name, "reject",
                             {"proposal": proposal_id, "reason": reason})
        return {"proposal_id": proposal_id, "status": "rejected"}

    def withdraw(self, caller: Caller, proposal_id: int) -> dict[str, Any]:
        caller.require(CONTRIBUTOR)
        with self._processing:
            proposal = self._held(proposal_id)
            if proposal["proposer_id"] != caller.user_id:
                raise NotAllowed("Only the person who proposed it can withdraw it.")
            self.state.update_proposal(proposal_id, status=WITHDRAWN, decided_at=now())
            self.state.audit(caller.user_id, caller.name, "withdraw", {"proposal": proposal_id})
        return {"proposal_id": proposal_id, "status": "withdrawn"}

    def my_proposals(self, caller: Caller) -> list[dict[str, Any]]:
        caller.require(CONTRIBUTOR)
        mine = []
        for status in (HELD, PUBLISHED, REJECTED, WITHDRAWN):
            for p in self.state.proposals_by_status(status):
                if p["proposer_id"] == caller.user_id:
                    mine.append({"proposal_id": p["id"], "title": p["title"],
                                 "status": PROPOSAL_WORDS[status],
                                 "page_status": self._pages_checked(p) if status == PUBLISHED else None,
                                 "decision_reason": p["decision_reason"]})
        return sorted(mine, key=lambda p: p["proposal_id"])

    def _pages_checked(self, proposal: dict[str, Any]) -> str:
        """For a live proposal: verified once a second person has checked every page it
        touched, otherwise unverified. Later changes by others can make a page unverified again."""
        statuses = {self.state.page_status(c["page_id"])["status"] for c in proposal["changes"]}
        return UNVERIFIED if UNVERIFIED in statuses else "verified"

    # ------------------------------------------------------------------
    # Verifying
    # ------------------------------------------------------------------

    def unverified_list(self, caller: Caller) -> list[dict[str, Any]]:
        caller.require(APPROVER)
        items = []
        for page in self.repo.list_pages():
            status = self.state.page_status(page.id)
            if status["status"] == UNVERIFIED:
                items.append({
                    "path": page.path, "title": page.title, "type": page.type,
                    "updated": page.updated,
                    "you_can_verify": caller.user_id not in status["unverified_by"],
                })
        return items

    def verify(self, caller: Caller, path: str) -> dict[str, Any]:
        caller.require(APPROVER)
        with self._processing:
            if not path.startswith("wiki/") or not self.repo.exists(path):
                raise NotAllowed(f"No page at {path}.")
            page = self.repo.read_page(path)
            status = self.state.page_status(page.id)
            if status["status"] != UNVERIFIED:
                return {"path": path, "status": "already_verified"}
            if caller.user_id in status["unverified_by"]:
                raise NotAllowed("You cannot verify a page whose unverified changes are your own.")
            self.state.mark_verified(page.id, caller.name)
            status = self.state.page_status(page.id)
            page.status = status["status"]
            page.last_verified = self._verified_label(status)
            self.repo.write_page(page)
            self.repo.publish(f"Verify {path}", f"{path} verified by {caller.name}")
            self.state.audit(caller.user_id, caller.name, "verify", {"path": path})
        return {"path": path, "status": "verified", "verified_by": caller.name}

    # ------------------------------------------------------------------
    # Admin
    # ------------------------------------------------------------------

    def get_settings(self, caller: Caller) -> dict[str, Any]:
        caller.require(ADMIN)
        return self.state.all_settings()

    def update_setting(self, caller: Caller, key: str, value: Any) -> dict[str, Any]:
        caller.require(ADMIN)
        if key == "review_level" and value not in REVIEW_LEVELS:
            raise NotAllowed(f"review_level must be one of: {', '.join(REVIEW_LEVELS)}.")
        if key == "review_before_publishing" and not isinstance(value, bool):
            raise NotAllowed("review_before_publishing must be true or false.")
        if key == "quick_lint" and not isinstance(value, bool):
            raise NotAllowed("quick_lint must be true or false.")
        if key == "deep_lint_schedule" and value not in LINT_SCHEDULES:
            raise NotAllowed(f"deep_lint_schedule must be one of: {', '.join(LINT_SCHEDULES)}.")
        if key == "stale_after_days" and not (isinstance(value, int) and not isinstance(value, bool)
                                              and 0 <= value <= 3650):
            raise NotAllowed("stale_after_days must be a whole number from 0 to 3650.")
        if key == "critical_types":
            unknown = set(value) - set(self.repo.page_types)
            if unknown:
                raise NotAllowed(f"Unknown page types: {', '.join(sorted(unknown))}.")
        old = self.state.get_setting(key)
        self.state.set_setting(key, value)
        self.state.audit(caller.user_id, caller.name, "setting_changed",
                         {"key": key, "from": old, "to": value})
        return {"key": key, "value": value}

    def report(self, caller: Caller, at: datetime | None = None) -> dict[str, Any]:
        """The numbers an admin watches: what the AI model has cost in tokens, and where
        the team's knowledge stands."""
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("The report needs the approver or admin role.")
        current = at or datetime.now(timezone.utc)
        stamp = lambda moment: moment.strftime("%Y-%m-%dT%H:%M:%SZ")  # noqa: E731
        today = current.replace(hour=0, minute=0, second=0, microsecond=0)
        periods = [("Today", stamp(today)),
                   ("Last 7 days", stamp(today - timedelta(days=6))),
                   ("Last 30 days", stamp(today - timedelta(days=29))),
                   ("All time", "")]
        pages = self.repo.list_pages()
        unverified = sum(1 for p in pages
                         if self.state.page_status(p.id)["status"] == UNVERIFIED)
        proposals = self.state.count_proposals()
        return {
            "model": str(getattr(self.model, "label", type(self.model).__name__)),
            "counts_tokens": hasattr(self.model, "on_usage"),
            "tokens": {
                "periods": [{"name": name, **self.state.token_totals(since)}
                            for name, since in periods],
                "by_purpose": self.state.token_groups("purpose", stamp(today - timedelta(days=29))),
                "by_model": self.state.token_groups("model"),
                "by_day": self.state.token_groups("day", stamp(today - timedelta(days=13))),
            },
            "knowledge": {
                "pages": len(pages),
                "verified": len(pages) - unverified,
                "unverified": unverified,
                "waiting": proposals.get(HELD, 0),
                "live": proposals.get(PUBLISHED, 0),
                "rejected": proposals.get(REJECTED, 0),
                "open_findings": len(self.state.open_findings()),
            },
        }

    def run_log(self, caller: Caller, limit: int = 100) -> dict[str, Any]:
        """When the server ran a skill by itself: every ingest run and every lint run."""
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("The run log needs the approver or admin role.")
        return {"runs": self.state.skill_runs(limit), "lint_built": True}

    # ------------------------------------------------------------------
    # Lint
    # ------------------------------------------------------------------

    def _lint(self, mode: str, changed: set[str] | None, started_by: str, reason: str
              ) -> dict[str, Any]:
        """Run lint and write the run to the run log. The caller holds the processing lock.

        quick: the changed pages and the pages that link to them.
        deep: the whole wiki, plus the wiki-wide checks.
        """
        started = time.monotonic()
        used_model = callable(getattr(self.model, "lint", None))
        label = (str(getattr(self.model, "label", "model")) if used_model
                 else "code checks only")
        try:
            result = self._lint_checks(mode, changed)
        except Exception as error:
            self.state.add_skill_run(
                skill="lint", mode=mode, started_by=started_by, reason=reason,
                subject="Every page" if mode == "deep" else "Changed pages", model=label,
                ok=False, outcome=f"Failed: {error}"[:300],
                duration_ms=int((time.monotonic() - started) * 1000))
            raise
        parts = [f"Looked at {result['pages_checked']} page(s)",
                 f"{result['new']} new finding(s)", f"{result['fixed']} no longer found",
                 f"{result['open']} open in total"]
        if result["repairs"]:
            parts.append(f"Repaired {len(result['repairs'])} link(s)")
        if result["model_note"]:
            parts.append(result["model_note"])
        self.state.add_skill_run(
            skill="lint", mode=mode, started_by=started_by, reason=reason,
            subject="Every page" if mode == "deep" else f"{result['pages_checked']} page(s)",
            model=label, ok=True, outcome=(". ".join(parts) + ".")[:300],
            duration_ms=int((time.monotonic() - started) * 1000))
        return result

    def _lint_checks(self, mode: str, changed: set[str] | None) -> dict[str, Any]:
        pages = self.repo.list_pages()
        files = lint.list_files(self.repo.root)
        if mode == "deep":
            in_scope = pages
            scope: set[str] | None = None
        else:
            scope = lint.neighbours(pages, set(changed or ()))
            in_scope = [p for p in pages if p.path in scope]

        # Mechanical repair first: a link whose target moved. It changes where a link
        # points, never what a page says, so it needs no approver.
        repairs: list[str] = []
        for page in in_scope:
            new_body, fixed = lint.repair_links(page, files)
            if fixed:
                page.body = new_body
                self.repo.write_page(page)
                repairs += fixed
        if repairs:
            self.repo.publish("Health check: repaired links",
                              f"The health check repaired {len(repairs)} link(s) whose target had moved")

        found: list[lint.Finding] = []
        for page in in_scope:
            found += lint.check_page(page, pages, files, self.repo.page_types)
        kinds: tuple[str, ...] = lint.PER_PAGE_KINDS
        if mode == "deep":
            for path in self.repo.unreadable_pages():
                found.append(lint.Finding("broken_header", path,
                                          "The header block is missing or can't be read."))
            found += lint.check_wiki(pages, files, date.today(),
                                     int(self.state.get_setting("stale_after_days")))
            kinds += lint.WIKI_WIDE_KINDS

        # The checks that need judgment. Only run when the model can do them.
        model_note = ""
        ask = getattr(self.model, "lint", None)
        if callable(ask) and in_scope:
            shown = in_scope[:LINT_MODEL_PAGE_LIMIT]
            try:
                raw = ask(self.repo.read_text("schema.md"),
                          [{"path": p.path, "type": p.type, "title": p.title, "body": p.body}
                           for p in shown])
                known = {p.path for p in pages}
                for item in raw:
                    kind, path = str(item.get("kind", "")), str(item.get("path", ""))
                    if kind not in lint.AI_KINDS or path not in known:
                        continue  # the model named a kind or a page that doesn't exist
                    other = str(item.get("other_path") or "")
                    message = str(item.get("message", "")).strip()[:500]
                    if other in known:
                        message = f"{message} (Other page: {other}.)"
                    found.append(lint.Finding(kind, path, message, other, source="ai"))
                # A quick run sees too little to say an AI finding has gone away.
                if mode == "deep" and len(shown) == len(in_scope):
                    kinds += lint.AI_KINDS
                if len(shown) < len(in_scope):
                    model_note = f"The AI checks covered the first {len(shown)} pages only"
            except Exception as error:
                model_note = f"The AI checks failed ({error})"[:120]

        counts = self.state.sync_findings(
            [{"fingerprint": f.fingerprint, "kind": f.kind, "path": f.path,
              "message": f.message, "source": f.source} for f in found],
            kinds, scope)
        return {"mode": mode, "pages_checked": len(in_scope), "repairs": repairs,
                "model_note": model_note, **counts}

    def run_lint(self, caller: Caller) -> dict[str, Any]:
        """Deep lint, run by hand."""
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("Running a health check needs the approver or admin role.")
        with self._processing:
            result = self._lint("deep", None, started_by=caller.name, reason="Run by hand")
        self.state.audit(caller.user_id, caller.name, "lint_run",
                         {"mode": "deep", "new": result["new"], "open": result["open"]})
        return result

    def deep_lint_due(self, at: datetime | None = None) -> bool:
        """Is a scheduled deep lint due? True when the schedule's interval has passed."""
        interval = LINT_SCHEDULES.get(str(self.state.get_setting("deep_lint_schedule")))
        if interval is None:
            return False
        last = self.state.last_skill_run("lint", "deep")
        if last is None:
            return True
        ran = datetime.strptime(last["at"], "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
        return (at or datetime.now(timezone.utc)) - ran >= interval

    def run_scheduled_lint(self, at: datetime | None = None) -> dict[str, Any] | None:
        """Called by the server's timer. Runs deep lint if the schedule says it is due."""
        if not self.deep_lint_due(at):
            return None
        with self._processing:
            schedule = self.state.get_setting("deep_lint_schedule")
            return self._lint("deep", None, started_by="schedule",
                              reason=f"The {schedule} schedule")

    def lint_report(self, caller: Caller) -> dict[str, Any]:
        """What lint has found, and which unverified pages to check first."""
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("Health check findings need the approver or admin role.")
        pages = self.repo.list_pages()
        unverified = {p.id for p in pages
                      if self.state.page_status(p.id)["status"] == UNVERIFIED}
        findings = [{"id": f["id"], "kind": f["kind"],
                     "kind_label": lint.KINDS.get(f["kind"], f["kind"]),
                     "path": f["page_path"], "message": f["message"], "source": f["source"],
                     "first_seen": f["first_seen"], "last_seen": f["last_seen"],
                     "page_exists": self.repo.exists(f["page_path"])}
                    for f in self.state.open_findings()]
        return {
            "findings": findings,
            "check_first": lint.rank_unverified(pages, unverified),
            "last_quick": self.state.last_skill_run("lint", "quick"),
            "last_deep": self.state.last_skill_run("lint", "deep"),
            "quick_lint": self.state.get_setting("quick_lint"),
            "deep_lint_schedule": self.state.get_setting("deep_lint_schedule"),
            "ai_checks": callable(getattr(self.model, "lint", None)),
            "can_dismiss": caller.has(APPROVER),
        }

    def dismiss_finding(self, caller: Caller, finding_id: int, reason: str) -> dict[str, Any]:
        """An approver decides a finding is not a problem. It stays dismissed."""
        caller.require(APPROVER)
        if not reason.strip():
            raise NotAllowed("Dismissing a finding needs a reason.")
        finding = self.state.get_finding(finding_id)
        if finding is None or finding["status"] != "open":
            raise NotAllowed(f"Finding {finding_id} is not open.")
        self.state.dismiss_finding(finding_id, caller.name, reason.strip())
        self.state.audit(caller.user_id, caller.name, "lint_finding_dismissed",
                         {"finding": finding_id, "kind": finding["kind"],
                          "path": finding["page_path"], "reason": reason.strip()})
        return {"finding_id": finding_id, "status": "dismissed"}

    def audit_trail(self, caller: Caller, limit: int = 50) -> list[dict[str, Any]]:
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("The audit trail needs the approver or admin role.")
        return self.state.audit_trail(limit)
