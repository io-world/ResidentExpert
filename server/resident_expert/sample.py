"""Loads a sample pack: a made-up team's people and written knowledge.

A blank expert has no pages and nobody in it but the first admin. A sample pack
fills one so a new person can see every screen with something real on it.

The pack's pages are written in advance, so loading needs no AI model and gives
the same result every time. But nothing is copied straight into the pages. Each
source goes through the real steps (propose, the rules, the rating, waiting or
going live, publish, reject, verify) as the sample people, so the audit trail,
the run log and the Review page hold a true record of how the knowledge got in.

A pack is a folder (see samples/support):

    pack.json   the people and the steps, in order
    sources/    the documents the sample people propose
    pages/      the page bodies written for those sources

In a page body, [[A page title]] is turned into a link to that page.
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any

from .auth import Caller
from .pages import page_path
from .service import WikiService

log = logging.getLogger("resident_expert.sample")

MARKER = "sample-pack"
_TITLE_LINK = re.compile(r"\[\[([^\]]+)\]\]")


class SampleError(Exception):
    """The pack could not be loaded as written."""


def read_pack(pack_dir: str) -> dict[str, Any]:
    with open(os.path.join(pack_dir, "pack.json"), encoding="utf-8") as handle:
        return json.load(handle)


def sample_people(pack_dir: str) -> list[dict[str, Any]]:
    """The pack's people, as the realm file needs them."""
    return read_pack(pack_dir)["people"]


class _PackModel:
    """Stands in for the AI model while a pack loads, handing back what the pack wrote."""

    label = "sample pack"

    def __init__(self) -> None:
        self.pages: list[dict[str, Any]] = []
        self.rating: tuple[str, str] = ("Low", "A routine addition.")
        self.findings: list[dict[str, str]] = []

    def pick_pages(self, index: str, source: str) -> list[str]:
        return []

    def ingest(self, schema, index, related, title, source):
        return [dict(page, action="create", page_id=None) for page in self.pages]

    def rate(self, rubric, changes):
        return self.rating

    def lint(self, schema, pages):
        return list(self.findings)


def loaded_pack(data_dir: str) -> str:
    """The name of the sample pack this expert was filled from, or "" for none."""
    try:
        with open(os.path.join(data_dir, MARKER), encoding="utf-8") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def load_sample(service: WikiService, pack_dir: str, data_dir: str) -> bool:
    """Fill an empty expert from a pack. Returns False when it already holds anything.

    Raises SampleError if a step does not turn out the way the pack says it should,
    so a pack can never half-load without anyone noticing.
    """
    if loaded_pack(data_dir) or service.repo.list_pages() or service.state.count_proposals():
        return False
    pack = read_pack(pack_dir)
    people = {
        person["username"]: Caller(user_id=person["id"], name=person["username"],
                                   roles=frozenset(person["roles"]))
        for person in pack["people"]
    }
    # Where each of the pack's pages will be filed, so [[Title]] can become a link.
    paths: dict[str, str] = {}
    for step in pack["steps"]:
        for page in step.get("pages", []):
            paths[page["title"]] = page_path(page["type"], page["title"], service.repo.page_types)

    def read(relative: str) -> str:
        with open(os.path.join(pack_dir, relative), encoding="utf-8") as handle:
            return handle.read().strip()

    def link(match: re.Match[str]) -> str:
        title = match.group(1).strip()
        if title not in paths:
            raise SampleError(f"A page links to [[{title}]], which is not in the pack.")
        return f"[{title}]({paths[title]})"

    def person(step: dict[str, Any]) -> Caller:
        return people[step["by"]]

    proposals: dict[str, int] = {}
    stand_in = _PackModel()
    real_model, service.model = service.model, stand_in
    try:
        for number, step in enumerate(pack["steps"], start=1):
            do = step["do"]
            if do == "setting":
                service.update_setting(person(step), step["key"], step["value"])
            elif do == "propose":
                stand_in.pages = [dict(page, body=_TITLE_LINK.sub(link, read(page["body"])))
                                  for page in step["pages"]]
                stand_in.rating = (step.get("rating", "Low"),
                                   step.get("rating_reason", "A routine addition."))
                result = service.propose(person(step), step["title"], read(step["source"]))
                if result.get("status") != step["expect"]:
                    raise SampleError(
                        f"Step {number} (\"{step['title']}\") came out as {result.get('status')}, "
                        f"and the pack expects {step['expect']}. Reason given: {result.get('why')}")
                proposals[step["title"]] = result["proposal_id"]
            elif do == "publish":
                result = service.publish(person(step), proposals[step["proposal"]])
                if result.get("status") != "live_verified":
                    raise SampleError(f"Step {number}: publishing \"{step['proposal']}\" "
                                      f"came out as {result.get('status')}.")
            elif do == "reject":
                service.reject(person(step), proposals[step["proposal"]], step["reason"])
            elif do == "verify":
                result = service.verify(person(step), paths[step["page"]])
                if result.get("status") != "verified":
                    raise SampleError(f"Step {number}: verifying \"{step['page']}\" "
                                      f"came out as {result.get('status')}.")
            elif do == "health_check":
                stand_in.findings = [
                    {"kind": finding["kind"], "path": paths[finding["page"]],
                     "other_path": paths.get(finding.get("other", ""), ""),
                     "message": finding["message"]}
                    for finding in step.get("findings", [])
                ]
                service.run_lint(person(step))
                stand_in.findings = []
            else:
                raise SampleError(f"Step {number}: the pack has an unknown step, \"{do}\".")
    finally:
        service.model = real_model

    with open(os.path.join(data_dir, MARKER), "w", encoding="utf-8") as handle:
        handle.write(pack["name"] + "\n")
    log.info("Loaded the %s sample pack: %d steps.", pack["name"], len(pack["steps"]))
    return True
