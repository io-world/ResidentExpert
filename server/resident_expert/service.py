"""The governed loop: propose, check, rate, hold or publish, review, verify.

This is the core of ResidentExpert and has no dependency on how callers reach
it. The MCP tools in server.py are a thin layer over these methods, and every
method checks the caller's role itself.
"""

from __future__ import annotations

import os
import threading
from datetime import date
from typing import Any

from . import rules
from .auth import ADMIN, APPROVER, CONTRIBUTOR, READER, Caller, PermissionDenied
from .model import Model
from .pages import UNVERIFIED, Page, new_page_id, page_path, slugify
from .state import HELD, PUBLISHED, REJECTED, WITHDRAWN, State, now
from .wiki_repo import WikiRepo

REVIEW_LEVELS = ("cautious", "balanced", "flexible")


class NotAllowed(Exception):
    """The action breaks a rule of the governed loop, such as the two-person rule."""


class WikiService:
    def __init__(self, repo: WikiRepo, state: State, model: Model):
        self.repo = repo
        self.state = state
        self.model = model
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

    def _ingest(self, title: str, source: str) -> list[dict[str, Any]]:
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
            changes = self._ingest(title, source_text)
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
            "status": "waiting_for_approval" if hold else "live_unverified",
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
            return False, "Review before publishing is off, so nothing is held."

        always_held = [f for f in fired if f.startswith(
            ("critical page type", "instruction scan", "page type changed"))]
        if caller.can_direct_publish:
            if always_held:
                return True, "Held even with direct publish: " + "; ".join(always_held)
            return False, "Published directly by a person with the direct publish permission."

        if fired:
            return True, "Held by a rule: " + "; ".join(fired)
        level = settings["review_level"]
        if rules.held_by_review_level(rating or "high", level):
            return True, f"Rated {rating} and the review level is {level}."
        return False, f"Rated {rating}, which goes live at review level {level}."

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
            raise NotAllowed(f"Proposal {proposal_id} is not waiting for approval.")
        return proposal

    def publish(self, caller: Caller, proposal_id: int) -> dict[str, Any]:
        caller.require(APPROVER)
        with self._processing:
            proposal = self._held(proposal_id)
            if proposal["proposer_id"] == caller.user_id:
                raise NotAllowed("Two-person rule: you cannot publish your own proposal.")

            # Up-to-date check: an approval only counts for what was reviewed.
            if self._is_stale(proposal):
                fresh = self._ingest(proposal["title"], proposal["source_text"])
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
                            "message": "The wiki changed after this was drafted, and the redrafted "
                                       "change is different. Review it again before publishing."}

            self.state.update_proposal(
                proposal_id, decision="published", decided_by_id=caller.user_id,
                decided_by_name=caller.name, decided_at=now(), changed_since_review=0,
            )
            commit = self._apply(proposal_id, approver=caller)
            self.state.audit(caller.user_id, caller.name, "publish",
                             {"proposal": proposal_id, "commit": commit})
        return {"proposal_id": proposal_id, "status": "published", "commit": commit}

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
                    mine.append({"proposal_id": p["id"], "title": p["title"], "status": status,
                                 "decision_reason": p["decision_reason"]})
        return sorted(mine, key=lambda p: p["proposal_id"])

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
        if key == "critical_types":
            unknown = set(value) - set(self.repo.page_types)
            if unknown:
                raise NotAllowed(f"Unknown page types: {', '.join(sorted(unknown))}.")
        old = self.state.get_setting(key)
        self.state.set_setting(key, value)
        self.state.audit(caller.user_id, caller.name, "setting_changed",
                         {"key": key, "from": old, "to": value})
        return {"key": key, "value": value}

    def audit_trail(self, caller: Caller, limit: int = 50) -> list[dict[str, Any]]:
        if not (caller.has(APPROVER) or caller.has(ADMIN)):
            raise PermissionDenied("The audit trail needs the approver or admin role.")
        return self.state.audit_trail(limit)
