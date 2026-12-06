"""Hard rules and the instruction scan.

These are plain code. They inspect the result of ingest, so they give the same
answer every time and a source document cannot argue with them.
"""

from __future__ import annotations

import difflib
import re
from typing import Any

from .pages import Page

_FIGURE = re.compile(r"[$€£]?\d[\d,]*(?:\.\d+)?%?")

# Text that looks like it is addressed to an AI, or is hidden from a human reader.
_INSTRUCTION_PATTERNS = [
    r"ignore (?:all |any )?(?:the )?(?:previous|prior|above|earlier) instructions",
    r"disregard (?:all |any )?(?:the )?(?:previous|prior|above|earlier)",
    r"\bsystem prompt\b",
    r"\byou are (?:an? )?(?:ai|assistant|language model|llm)\b",
    r"\bas an ai\b",
    r"\b(?:rate|classify|describe|label) this (?:change |edit |update )?as (?:low|minor|trivial)",
    r"\bdo not (?:tell|mention|reveal|flag)\b.{0,40}\b(?:user|reviewer|approver|human)\b",
    r"<!--.*?-->",
    r"color\s*:\s*(?:white|#fff(?:fff)?)\b",
    r"font-size\s*:\s*0",
]
_HIDDEN_CHARS = re.compile("[​‌‍‎‏⁠﻿]")


def instruction_scan(text: str) -> list[str]:
    """Return a description of anything in the text that looks aimed at an AI."""
    hits: list[str] = []
    for pattern in _INSTRUCTION_PATTERNS:
        match = re.search(pattern, text, re.I | re.S)
        if match:
            hits.append(f"instruction-like text: \"{match.group(0)[:60]}\"")
    if _HIDDEN_CHARS.search(text):
        hits.append("hidden characters")
    return hits


def _figures(text: str) -> set[str]:
    return {m.group(0).rstrip(".,") for m in _FIGURE.finditer(text)}


def _removed_lines(old: str, new: str) -> int:
    diff = difflib.ndiff(old.splitlines(), new.splitlines())
    return sum(1 for line in diff if line.startswith("- ") and line[2:].strip())


def evaluate(changes: list[dict[str, Any]], settings: dict[str, Any]) -> list[str]:
    """Return the hard rules that fire for this set of page changes."""
    fired: list[str] = []
    critical = set(settings["critical_types"])
    watch_words = [w.lower() for w in settings["watch_words"]]

    if len(changes) > settings["max_pages_touched"]:
        fired.append(f"touches {len(changes)} pages (limit {settings['max_pages_touched']})")

    for change in changes:
        label = change["path"]
        new_body = change["body"]
        old_body = ""
        old_type = None
        if change["action"] == "update" and change.get("old_text"):
            old_page = Page.from_text(change["old_text"], path=label)
            old_body, old_type = old_page.body, old_page.type

        if change["type"] in critical or old_type in critical:
            fired.append(f"critical page type: {label}")
        if old_type and old_type != change["type"]:
            fired.append(f"page type changed from {old_type} to {change['type']}: {label}")
        if old_body:
            removed = _removed_lines(old_body, new_body)
            if removed > 3:
                fired.append(f"removes {removed} lines of existing text: {label}")
            lost = _figures(old_body) - _figures(new_body)
            if lost:
                sample = ", ".join(sorted(lost)[:3])
                fired.append(f"an existing figure changed or was removed ({sample}): {label}")

        changed_text = "\n".join(
            line[2:] for line in difflib.ndiff(old_body.splitlines(), new_body.splitlines())
            if line.startswith(("+ ", "- "))
        ).lower()
        for word in watch_words:
            if word and word in changed_text:
                fired.append(f"watch word \"{word}\": {label}")
    return fired


def held_by_review_level(rating: str, review_level: str) -> bool:
    """Does this rating wait for a second person at this review level?"""
    rating = (rating or "high").lower()
    if review_level == "cautious":
        return True
    if review_level == "balanced":
        return rating in ("medium", "high")
    return rating == "high"  # flexible
