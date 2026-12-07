"""Writes the Keycloak realm file for this installation.

keycloak/realm.json is a template. It is in a public repository, so it holds
no people and no passwords, and its addresses say https://localhost. This
module fills in what belongs to one installation, all of it from .env:

- the address people reach the expert by
- the first admin, the one person a blank expert starts with
- with a sample pack, the pack's made-up people, who share one sample password

Run inside Docker by the realm-setup service (see docker-compose.yml):

    python -m resident_expert.realm_setup /in/realm.json /out/realm.json
"""

from __future__ import annotations

import json
import os
import re
import sys
from typing import Any

from .sample import sample_people

TEMPLATE_URL = "https://localhost"
MIN_PASSWORD_LENGTH = 12
_USER_NAME = re.compile(r"^[a-z0-9][a-z0-9._-]{1,39}$")

# The first admin runs the expert and can also check other people's changes, so a
# new installation is usable before anyone else has been added.
FIRST_ADMIN_GROUPS = ["/Admins", "/Approvers"]


class RealmError(ValueError):
    """The settings given are not safe or not complete."""


def _password(value: str) -> list[dict[str, Any]]:
    return [{"type": "password", "value": value, "temporary": False}]


def build_realm(template: dict, public_url: str, first_admin: str, first_admin_password: str,
                people: list[dict[str, Any]] | None = None, sample_password: str = "") -> dict:
    """Return the realm for one installation."""
    public_url = public_url.rstrip("/")
    if not public_url.startswith("https://") or len(public_url) <= len("https://"):
        raise RealmError("Set RESIDENTEXPERT_HOST_NAME in .env to the name people reach this expert by.")
    first_admin = first_admin.strip().lower()
    if not _USER_NAME.match(first_admin):
        raise RealmError("Set RESIDENTEXPERT_FIRST_ADMIN in .env to a user name for the first admin: "
                         "lower-case letters, digits, dots and dashes.")
    if len(first_admin_password) < MIN_PASSWORD_LENGTH:
        raise RealmError(f"Set RESIDENTEXPERT_FIRST_ADMIN_PASSWORD in .env to a password of your own, "
                         f"at least {MIN_PASSWORD_LENGTH} characters.")
    people = people or []
    if people and len(sample_password) < MIN_PASSWORD_LENGTH:
        raise RealmError(f"The sample needs RESIDENTEXPERT_SAMPLE_PASSWORD in .env: one password of your own "
                         f"for the sample people, at least {MIN_PASSWORD_LENGTH} characters.")
    if first_admin in {person["username"] for person in people}:
        raise RealmError(f"RESIDENTEXPERT_FIRST_ADMIN is \"{first_admin}\", which is also one of the sample "
                         "people. Choose a different name.")

    # Every place the realm names the expert's address: the audience on tokens,
    # and where the browser may be sent back to after sign-in and sign-out.
    realm = json.loads(json.dumps(template).replace(TEMPLATE_URL, public_url))
    realm["users"] = [{
        "username": first_admin, "enabled": True, "emailVerified": True,
        "email": f"{first_admin}@first-admin.invalid",
        "firstName": "First", "lastName": "Admin",
        "credentials": _password(first_admin_password), "groups": list(FIRST_ADMIN_GROUPS),
    }]
    for person in people:
        realm["users"].append({
            # A fixed id, so the history the sample pack writes belongs to this person.
            "id": person["id"], "username": person["username"], "enabled": True,
            "emailVerified": True, "email": person["email"],
            "firstName": person["firstName"], "lastName": person["lastName"],
            "credentials": _password(sample_password), "groups": [person["group"]],
        })
    return realm


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python -m resident_expert.realm_setup <realm.json> <output.json>")
        return 2
    with open(argv[1], encoding="utf-8") as source:
        template = json.load(source)
    sample = os.environ.get("RESIDENTEXPERT_SAMPLE", "").strip()
    samples_dir = os.environ.get("RESIDENTEXPERT_SAMPLES_DIR", "samples")
    try:
        people = []
        if sample:
            pack_dir = os.path.join(samples_dir, os.path.basename(sample))
            if not os.path.isfile(os.path.join(pack_dir, "pack.json")):
                raise RealmError(f"There is no sample called \"{sample}\".")
            people = sample_people(pack_dir)
        realm = build_realm(
            template,
            os.environ.get("RESIDENTEXPERT_PUBLIC_URL", ""),
            os.environ.get("RESIDENTEXPERT_FIRST_ADMIN", ""),
            os.environ.get("RESIDENTEXPERT_FIRST_ADMIN_PASSWORD", ""),
            people,
            os.environ.get("RESIDENTEXPERT_SAMPLE_PASSWORD", ""),
        )
    except RealmError as error:
        print(f"ResidentExpert did not start: {error}")
        return 1
    with open(argv[2], "w", encoding="utf-8") as target:
        json.dump(realm, target, indent=2)
    names = ", ".join(user["username"] for user in realm["users"])
    kind = f"the {sample} sample" if sample else "a blank expert"
    print(f"Realm written for {os.environ.get('RESIDENTEXPERT_PUBLIC_URL')}, {kind}. People: {names}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
