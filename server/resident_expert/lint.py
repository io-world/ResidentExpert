"""Lint: the checks that keep the wiki healthy.

Everything in this file is plain code, so it gives the same answer every time
and costs nothing to run. The checks that need judgment (contradictions,
near-duplicates, pages that don't fit their type) are asked of the server's
model in service.py and are kept apart from these.

Two modes share the checks:
- quick lint looks at the pages a publish just changed, and the pages that link to them
- deep lint looks at the whole wiki and adds the checks that only make sense wiki-wide
"""

from __future__ import annotations

import os
import posixpath
import re
from dataclasses import dataclass
from datetime import date
from typing import Any

from . import rules
from .pages import Page

MAX_LINES = 400

# What each kind of finding is called on screen.
KINDS = {
    "broken_header": "Page can't be read",
    "broken_link": "Broken link",
    "missing_source": "Missing source",
    "missing_field": "Missing header field",
    "wrong_folder": "Filed under the wrong type",
    "instruction_text": "Instruction-like text",
    "duplicate_title": "Duplicate title",
    "too_long": "Page too long",
    "missing_page": "Linked page doesn't exist",
    "orphan": "Orphan page",
    "stale": "Not updated in a long time",
    # Found by the AI, not by code.
    "contradiction": "Contradiction between pages",
    "near_duplicate": "Pages that cover the same thing",
    "wrong_type": "Page doesn't fit its type",
    "stale_content": "Content looks out of date",
    "gap": "Something the wiki should cover",
}
PER_PAGE_KINDS = ("broken_header", "broken_link", "missing_source", "missing_field",
                  "wrong_folder", "instruction_text", "duplicate_title", "too_long")
WIKI_WIDE_KINDS = ("missing_page", "orphan", "stale")
AI_KINDS = ("contradiction", "near_duplicate", "wrong_type", "stale_content", "gap")

_LINK = re.compile(r"(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
_NOT_A_FILE = re.compile(r"^(?:[a-z][a-z0-9+.-]*:|#|//)", re.I)


@dataclass(frozen=True)
class Finding:
    kind: str
    path: str      # the page the finding is about
    message: str
    key: str = ""  # tells apart two findings of the same kind on the same page
    source: str = "code"

    @property
    def fingerprint(self) -> str:
        return f"{self.kind}|{self.path}|{self.key}"


def resolve(page_path: str, target: str) -> str | None:
    """The file a link points at, relative to the wiki's root. None for web links."""
    target = target.split("#", 1)[0].split("?", 1)[0]
    if not target or _NOT_A_FILE.match(target):
        return None
    if target.startswith(("wiki/", "raw/")):
        return posixpath.normpath(target)
    resolved = posixpath.normpath(posixpath.join(posixpath.dirname(page_path), target))
    return None if resolved.startswith("..") else resolved


def links(page: Page) -> list[tuple[str, str]]:
    """Every link in the page body that points at a file: (as written, resolved)."""
    found = []
    for match in _LINK.finditer(page.body):
        resolved = resolve(page.path, match.group(1))
        if resolved:
            found.append((match.group(1), resolved))
    return found


def inbound(pages: list[Page]) -> dict[str, set[str]]:
    """For each page path, the pages that link to it."""
    result: dict[str, set[str]] = {p.path: set() for p in pages}
    for page in pages:
        for _written, target in links(page):
            if target in result and target != page.path:
                result[target].add(page.path)
    return result


def neighbours(pages: list[Page], changed: set[str]) -> set[str]:
    """The changed pages plus every page that links to one of them."""
    scope = set(changed)
    for page in pages:
        if any(target in changed for _written, target in links(page)):
            scope.add(page.path)
    return scope


def check_page(page: Page, pages: list[Page], files: set[str],
               page_types: dict[str, str]) -> list[Finding]:
    """The checks that look at one page at a time."""
    found: list[Finding] = []
    for written, target in links(page):
        if target not in files:
            found.append(Finding("broken_link", page.path,
                                 f"Links to {written}, which doesn't exist.", target))
    for source in page.sources:
        if source not in files:
            found.append(Finding("missing_source", page.path,
                                 f"Cites {source}, which is not in the wiki's sources.", source))
    for name in ("title", "type", "description"):
        if not str(getattr(page, name)).strip():
            found.append(Finding("missing_field", page.path,
                                 f"The header has no {name}.", name))
    if page.type and page.type not in page_types:
        found.append(Finding("missing_field", page.path,
                             f"The header's type \"{page.type}\" is not a page type of this wiki.",
                             "unknown-type"))
    folder = page_types.get(page.type)
    if folder and not page.path.startswith(f"wiki/{folder}/"):
        found.append(Finding("wrong_folder", page.path,
                             f"Its type is {page.type}, but it is not filed under wiki/{folder}/."))
    for hit in dict.fromkeys(rules.instruction_scan(page.body)):
        found.append(Finding("instruction_text", page.path, hit[:1].upper() + hit[1:] + ".", hit))
    line_count = page.body.count("\n") + 1
    if line_count > MAX_LINES:
        found.append(Finding("too_long", page.path,
                             f"{line_count} lines. Pages over {MAX_LINES} lines should be split."))
    mine = page.title.strip().lower()
    if mine:
        for other in pages:
            if other.path == page.path:
                continue
            names = {other.title.strip().lower(), *(a.strip().lower() for a in other.aliases)}
            if mine in names:
                found.append(Finding("duplicate_title", page.path,
                                     f"Has the same name as {other.path}.", other.path))
    return found


def check_wiki(pages: list[Page], files: set[str], today: date,
               stale_after_days: int) -> list[Finding]:
    """The checks that only make sense across the whole wiki. Deep lint only."""
    found: list[Finding] = []
    wanted: dict[str, list[str]] = {}
    for page in pages:
        for _written, target in links(page):
            if target not in files and target.startswith("wiki/") and target.endswith(".md"):
                wanted.setdefault(target, []).append(page.path)
    for target, askers in sorted(wanted.items()):
        who = ", ".join(sorted(set(askers)))
        found.append(Finding("missing_page", target, f"Linked from {who}, but there is no such page."))

    links_in = inbound(pages)
    if len(pages) > 1:
        for page in pages:
            if not links_in[page.path]:
                found.append(Finding("orphan", page.path, "No other page links to this one."))

    for page in pages:
        try:
            age = (today - date.fromisoformat(page.updated[:10])).days
        except ValueError:
            continue
        if stale_after_days > 0 and age > stale_after_days:
            found.append(Finding("stale", page.path,
                                 f"Last updated {page.updated[:10]}, {age} days ago."))
    return found


def repair_links(page: Page, files: set[str]) -> tuple[str, list[str]]:
    """Fix links whose target moved. Returns the new body and a line per repair.

    Only repairs a link when exactly one page has the same file name, so the
    fix is certain. It changes where a link points, never what the page says.
    """
    by_name: dict[str, list[str]] = {}
    for path in files:
        if path.startswith("wiki/") and path.endswith(".md"):
            by_name.setdefault(posixpath.basename(path), []).append(path)
    repairs: list[str] = []

    def fix(match: re.Match[str]) -> str:
        written = match.group(1)
        target = resolve(page.path, written)
        if not target or target in files:
            return match.group(0)
        candidates = by_name.get(posixpath.basename(target), [])
        if len(candidates) != 1:
            return match.group(0)
        anchor = written[len(written.split("#", 1)[0]):]
        new = posixpath.relpath(candidates[0], posixpath.dirname(page.path)) + anchor
        repairs.append(f"{page.path}: {written} now points to {candidates[0]}")
        start = match.start(1) - match.start(0)
        whole = match.group(0)
        return whole[:start] + new + whole[start + len(written):]

    return _LINK.sub(fix, page.body), repairs


def rank_unverified(pages: list[Page], unverified_ids: set[str]) -> list[dict[str, Any]]:
    """Unverified pages, most worth checking first.

    Critical pages come first, then pages many others rely on, then the oldest.
    """
    links_in = inbound(pages)
    rows = []
    for page in pages:
        if page.id not in unverified_ids:
            continue
        relied_on = len(links_in[page.path])
        reasons = []
        if page.critical:
            reasons.append("critical page type")
        if relied_on:
            reasons.append(f"{relied_on} page{'s' if relied_on != 1 else ''} link to it")
        rows.append({"path": page.path, "title": page.title, "type": page.type,
                     "updated": page.updated, "critical": page.critical,
                     "linked_from": relied_on,
                     "why": ", ".join(reasons) or "oldest unverified first"})
    rows.sort(key=lambda r: (not r["critical"], -r["linked_from"], r["updated"], r["path"]))
    return rows


def list_files(root: str) -> set[str]:
    """Every file under wiki/ and raw/, as paths relative to the wiki's root."""
    files: set[str] = set()
    for top in ("wiki", "raw"):
        for folder, _dirs, names in os.walk(os.path.join(root, top)):
            for name in names:
                rel = os.path.relpath(os.path.join(folder, name), root)
                files.add(rel.replace(os.sep, "/"))
    return files
