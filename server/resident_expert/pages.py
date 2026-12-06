"""Wiki pages: the header block, the body, and where a page is filed.

The AI writes the title, description, topics, aliases, and body. Code writes
the id, status, critical flag, sources, and dates, so governance never depends
on what the AI produced.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, field
from datetime import date

import yaml

# The generic default page types. Each type has its own folder.
DEFAULT_PAGE_TYPES = {
    "entity": "entities",
    "concept": "concepts",
    "procedure": "procedures",
    "decision": "decisions",
    "source": "sources",
}

VERIFIED = "verified"
UNVERIFIED = "unverified"

_HEADER = re.compile(r"\A---\n(.*?)\n---\n?(.*)\Z", re.S)


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:80] or "untitled"


def new_page_id() -> str:
    return uuid.uuid4().hex[:16]


@dataclass
class Page:
    id: str
    title: str
    type: str
    description: str = ""
    topics: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)
    status: str = UNVERIFIED
    critical: bool = False
    last_verified: str = ""
    updated: str = ""
    body: str = ""
    path: str = ""  # relative to the repository root, e.g. wiki/procedures/x.md

    def to_text(self) -> str:
        header = {
            "id": self.id,
            "title": self.title,
            "type": self.type,
            "description": self.description,
            "topics": self.topics,
            "aliases": self.aliases,
            "sources": self.sources,
            "status": self.status,
            "critical": self.critical,
            "last_verified": self.last_verified,
            "updated": self.updated or date.today().isoformat(),
        }
        dumped = yaml.safe_dump(header, sort_keys=False, allow_unicode=True).strip()
        return f"---\n{dumped}\n---\n\n{self.body.strip()}\n"

    @classmethod
    def from_text(cls, text: str, path: str = "") -> "Page":
        match = _HEADER.match(text)
        if not match:
            raise ValueError(f"{path or 'page'} has no header block")
        header = yaml.safe_load(match.group(1)) or {}
        return cls(
            id=str(header.get("id", "")),
            title=str(header.get("title", "")),
            type=str(header.get("type", "")),
            description=str(header.get("description", "")),
            topics=list(header.get("topics") or []),
            aliases=list(header.get("aliases") or []),
            sources=list(header.get("sources") or []),
            status=str(header.get("status", UNVERIFIED)),
            critical=bool(header.get("critical", False)),
            last_verified=str(header.get("last_verified") or ""),
            updated=str(header.get("updated") or ""),
            body=match.group(2).strip(),
            path=path,
        )


def page_path(page_type: str, title: str, page_types: dict[str, str]) -> str:
    """Where a new page of this type and title is filed."""
    folder = page_types.get(page_type, page_types.get("concept", "concepts"))
    name = slugify(title)
    if page_type == "decision":
        name = f"{date.today().isoformat()}-{name}"
    return f"wiki/{folder}/{name}.md"
