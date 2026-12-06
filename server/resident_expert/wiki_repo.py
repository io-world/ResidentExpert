"""The wiki's files, kept in a git repository.

Pages in git are the source of truth. The index and log are built by code
every time something is published, so they are never part of a proposal and
never out of date.
"""

from __future__ import annotations

import os
import subprocess
from datetime import datetime, timezone

from .pages import DEFAULT_PAGE_TYPES, Page

SCHEMA_TEXT = """# Schema

Page types for this wiki, and the folder each one lives in.

{types}

Rules:
- One subject per page. Split a page that grows past about 400 lines.
- Every page starts with a header block. Code fills in id, status, critical,
  sources, last_verified and updated.
- Link to other pages by their path.
"""


class WikiRepo:
    def __init__(self, root: str, page_types: dict[str, str] | None = None):
        self.root = root
        self.page_types = dict(page_types or DEFAULT_PAGE_TYPES)

    # -- setup ---------------------------------------------------------

    def _git(self, *args: str) -> str:
        result = subprocess.run(
            ["git", "-C", self.root, *args], capture_output=True, text=True, check=True
        )
        return result.stdout.strip()

    def ensure_initialized(self) -> None:
        os.makedirs(self.root, exist_ok=True)
        if not os.path.isdir(os.path.join(self.root, ".git")):
            subprocess.run(["git", "init", "-q", "-b", "main", self.root], check=True)
            self._git("config", "user.name", "ResidentExpert")
            self._git("config", "user.email", "resident-expert@localhost")
        os.makedirs(os.path.join(self.root, "raw"), exist_ok=True)
        for folder in self.page_types.values():
            os.makedirs(os.path.join(self.root, "wiki", folder), exist_ok=True)
        schema = os.path.join(self.root, "schema.md")
        if not os.path.exists(schema):
            types = "\n".join(f"- {t}: wiki/{f}/" for t, f in self.page_types.items())
            with open(schema, "w") as handle:
                handle.write(SCHEMA_TEXT.format(types=types))
        if not self._has_head():
            self.rebuild_indexes()
            self._commit("Set up the wiki")

    def _has_head(self) -> bool:
        probe = subprocess.run(
            ["git", "-C", self.root, "rev-parse", "--verify", "-q", "HEAD"],
            capture_output=True,
            text=True,
        )
        return probe.returncode == 0

    # -- reading -------------------------------------------------------

    def _abs(self, rel_path: str) -> str:
        full = os.path.normpath(os.path.join(self.root, rel_path))
        if not full.startswith(os.path.normpath(self.root) + os.sep):
            raise ValueError("path is outside the wiki")
        return full

    def exists(self, rel_path: str) -> bool:
        return os.path.isfile(self._abs(rel_path))

    def read_text(self, rel_path: str) -> str:
        with open(self._abs(rel_path)) as handle:
            return handle.read()

    def read_page(self, rel_path: str) -> Page:
        return Page.from_text(self.read_text(rel_path), path=rel_path)

    def list_pages(self) -> list[Page]:
        pages: list[Page] = []
        wiki_root = os.path.join(self.root, "wiki")
        for folder, _dirs, files in os.walk(wiki_root):
            for name in sorted(files):
                if not name.endswith(".md") or name in ("index.md", "log.md"):
                    continue
                rel = os.path.relpath(os.path.join(folder, name), self.root)
                try:
                    pages.append(self.read_page(rel))
                except Exception:
                    continue  # lint reports pages with a broken header
        return sorted(pages, key=lambda p: p.path)

    def unreadable_pages(self) -> list[str]:
        """Pages whose header block is missing or broken. list_pages leaves these out."""
        broken: list[str] = []
        for folder, _dirs, files in os.walk(os.path.join(self.root, "wiki")):
            for name in sorted(files):
                if not name.endswith(".md") or name in ("index.md", "log.md"):
                    continue
                rel = os.path.relpath(os.path.join(folder, name), self.root).replace(os.sep, "/")
                try:
                    self.read_page(rel)
                except Exception:
                    broken.append(rel)
        return sorted(broken)

    def find_by_id(self, page_id: str) -> Page | None:
        for page in self.list_pages():
            if page.id == page_id:
                return page
        return None

    # -- writing -------------------------------------------------------

    def write_text(self, rel_path: str, text: str) -> None:
        full = self._abs(rel_path)
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w") as handle:
            handle.write(text)

    def write_page(self, page: Page) -> None:
        self.write_text(page.path, page.to_text())

    def rebuild_indexes(self) -> None:
        """Build the main index and one index per folder from the page headers."""
        pages = self.list_pages()
        lines = ["# Index", "", "Built by code from the page headers. Do not edit.", ""]
        for page_type, folder in self.page_types.items():
            in_folder = [p for p in pages if p.path.startswith(f"wiki/{folder}/")]
            lines.append(f"- [{folder}/]({folder}/index.md): {len(in_folder)} pages ({page_type})")
            folder_lines = [f"# {folder}", "", "Built by code. Do not edit.", ""]
            for page in in_folder:
                mark = "" if page.status == "verified" else " (unverified)"
                name = os.path.basename(page.path)
                folder_lines.append(f"- [{page.title}]({name}){mark}: {page.description}")
            self.write_text(f"wiki/{folder}/index.md", "\n".join(folder_lines) + "\n")
        self.write_text("wiki/index.md", "\n".join(lines) + "\n")

    def append_log(self, entry: str) -> None:
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        path = "wiki/log.md"
        existing = self.read_text(path) if self.exists(path) else "# Log\n\nBuilt by code.\n\n"
        self.write_text(path, existing + f"- {stamp}: {entry}\n")

    def _commit(self, message: str) -> str:
        self._git("add", "-A")
        status = self._git("status", "--porcelain")
        if status:
            self._git("commit", "-q", "-m", message)
        return self._git("rev-parse", "HEAD")

    def publish(self, message: str, log_entry: str) -> str:
        """Rebuild the indexes and log, then record everything as one commit."""
        self.rebuild_indexes()
        self.append_log(log_entry)
        return self._commit(message)

    def revert(self, commit: str, log_entry: str) -> str:
        self._git("revert", "--no-edit", commit)
        return self.publish(f"Revert {commit[:8]}", log_entry)

    def head(self) -> str:
        return self._git("rev-parse", "HEAD")
