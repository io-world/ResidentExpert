"""Who is calling, and what they are allowed to do.

Keycloak issues the tokens. This module checks them and turns one into a
Caller. Every skill checks the Caller's role before doing anything; nothing
relies on the AI client to hide or restrict a tool.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any

import jwt
from jwt import PyJWKClient

log = logging.getLogger("resident_expert.auth")

# Roles, as defined in the design doc. Each builds on the one before it.
READER = "reader"
CONTRIBUTOR = "contributor"
APPROVER = "approver"
ADMIN = "admin"
DIRECT_PUBLISH = "direct_publish"  # a permission granted to individual approvers

_INCLUDES = {
    READER: {READER, CONTRIBUTOR, APPROVER, ADMIN},
    CONTRIBUTOR: {CONTRIBUTOR, APPROVER},
    APPROVER: {APPROVER},
    ADMIN: {ADMIN},
}


class PermissionDenied(Exception):
    """The caller's role does not allow this action."""


@dataclass(frozen=True)
class Caller:
    user_id: str
    name: str
    roles: frozenset[str] = field(default_factory=frozenset)

    def has(self, role: str) -> bool:
        """True when the caller holds the role or a role that includes it."""
        return bool(self.roles & _INCLUDES[role])

    @property
    def can_direct_publish(self) -> bool:
        return self.has(APPROVER) and DIRECT_PUBLISH in self.roles

    def require(self, role: str) -> None:
        if not self.has(role):
            raise PermissionDenied(
                f"{self.name} needs the {role} role for this. "
                f"Current roles: {', '.join(sorted(self.roles)) or 'none'}."
            )


def caller_from_claims(claims: dict[str, Any], roles_client: str) -> Caller:
    """Build a Caller from the claims of a verified Keycloak token."""
    client_roles = claims.get("resource_access", {}).get(roles_client, {}).get("roles", [])
    name = claims.get("preferred_username") or claims.get("name") or claims.get("sub", "unknown")
    return Caller(user_id=claims.get("sub", name), name=name, roles=frozenset(client_roles))


class KeycloakVerifier:
    """Checks a bearer token: signature, issuer, expiry, and audience.

    The audience check is what ties a token to this wiki. A token issued for
    another service is refused even if Keycloak signed it.
    """

    def __init__(self, jwks_url: str, issuer: str, audience: str):
        self._jwks = PyJWKClient(jwks_url, cache_keys=True, lifespan=600)
        self._issuer = issuer
        self._audience = audience

    def verify(self, token: str) -> dict[str, Any] | None:
        try:
            key = self._jwks.get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                key.key,
                algorithms=["RS256", "ES256", "PS256"],
                issuer=self._issuer,
                audience=self._audience,
                options={"require": ["exp", "iss", "aud", "sub"]},
            )
        except Exception as error:
            # Any failure means no access. The reason goes to the server log, not the caller.
            log.warning("token refused: %s: %s", type(error).__name__, error)
            return None
