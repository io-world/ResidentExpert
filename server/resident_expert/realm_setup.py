"""Writes the Keycloak realm file for this installation.

keycloak/realm.json is a template. It is in a public repository, so it holds
no passwords, and its addresses say https://localhost. Each installation has
its own address and its own password for the five test people, both set in
.env. This module fills them in and writes the file Keycloak imports.

Run inside Docker by the realm-setup service (see docker-compose.yml):

    python -m resident_expert.realm_setup /in/realm.json /out/realm.json
"""

from __future__ import annotations

import json
import os
import sys

TEMPLATE_URL = "https://localhost"
MIN_PASSWORD_LENGTH = 12


class RealmError(ValueError):
    """The settings given are not safe or not complete."""


def build_realm(template: dict, public_url: str, password: str) -> dict:
    """Return the realm for the given address and test password."""
    public_url = public_url.rstrip("/")
    if not public_url.startswith("https://") or len(public_url) <= len("https://"):
        raise RealmError("Set RE_HOST_NAME in .env to the name people reach this expert by.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise RealmError(
            f"Set RE_TEST_PASSWORD in .env to a password of your own, "
            f"at least {MIN_PASSWORD_LENGTH} characters."
        )

    # Every place the realm names the expert's address: the audience on tokens,
    # and where the browser may be sent back to after sign-in and sign-out.
    realm = json.loads(json.dumps(template).replace(TEMPLATE_URL, public_url))
    for user in realm.get("users", []):
        user["credentials"] = [{"type": "password", "value": password, "temporary": False}]
    return realm


def main(argv: list[str]) -> int:
    if len(argv) != 3:
        print("usage: python -m resident_expert.realm_setup <realm.json> <output.json>")
        return 2
    with open(argv[1], encoding="utf-8") as source:
        template = json.load(source)
    try:
        realm = build_realm(
            template,
            os.environ.get("RE_PUBLIC_URL", ""),
            os.environ.get("RE_TEST_PASSWORD", ""),
        )
    except RealmError as error:
        print(f"ResidentExpert did not start: {error}")
        return 1
    with open(argv[2], "w", encoding="utf-8") as target:
        json.dump(realm, target, indent=2)
    users = ", ".join(user["username"] for user in realm.get("users", []))
    print(f"Realm written for {os.environ.get('RE_PUBLIC_URL')}. Test users: {users}.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
