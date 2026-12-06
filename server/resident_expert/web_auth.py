"""Browser sign-in for the web pages.

A person signs in on Keycloak's own login page. This server then holds their
token in a server-side session and gives the browser only a random session
cookie. The token is checked the same way as for AI clients, and refreshed in
the background so role changes in Keycloak take effect within minutes.
"""

from __future__ import annotations

import base64
import logging
import hashlib
import secrets
import time
from dataclasses import dataclass, field
from typing import Any
from urllib.parse import urlencode

import httpx

from .auth import Caller, KeycloakVerifier, caller_from_claims

COOKIE = "re_session"
log = logging.getLogger("resident_expert.web_auth")


@dataclass
class Session:
    access_token: str = ""
    refresh_token: str = ""
    id_token: str = ""
    csrf: str = field(default_factory=lambda: secrets.token_urlsafe(24))
    created: float = field(default_factory=time.time)


@dataclass
class PendingLogin:
    verifier: str
    created: float = field(default_factory=time.time)


class WebAuth:
    def __init__(self, *, verifier: KeycloakVerifier, roles_client: str, client_id: str,
                 public_url: str, issuer_url: str, internal_issuer_url: str):
        self._verifier = verifier
        self._roles_client = roles_client
        self._client_id = client_id
        self._public_url = public_url.rstrip("/")
        self._auth_url = f"{issuer_url}/protocol/openid-connect/auth"
        self._logout_url = f"{issuer_url}/protocol/openid-connect/logout"
        # The token endpoint is called from this server, so it uses the address
        # Keycloak has inside Docker, not the one the browser sees.
        self._token_url = f"{internal_issuer_url}/protocol/openid-connect/token"
        self._sessions: dict[str, Session] = {}
        self._pending: dict[str, PendingLogin] = {}

    @property
    def secure_cookie(self) -> bool:
        return self._public_url.startswith("https://")

    @property
    def redirect_uri(self) -> str:
        return f"{self._public_url}/auth/callback"

    # -- signing in ----------------------------------------------------

    def start_login(self) -> str:
        """Return the Keycloak address to send the browser to."""
        self._drop_stale_pending()
        state = secrets.token_urlsafe(24)
        code_verifier = secrets.token_urlsafe(48)
        self._pending[state] = PendingLogin(code_verifier)
        challenge = base64.urlsafe_b64encode(
            hashlib.sha256(code_verifier.encode()).digest()
        ).rstrip(b"=").decode()
        return self._auth_url + "?" + urlencode({
            "client_id": self._client_id,
            "response_type": "code",
            "scope": "openid",
            "redirect_uri": self.redirect_uri,
            "state": state,
            "code_challenge": challenge,
            "code_challenge_method": "S256",
        })

    def _drop_stale_pending(self) -> None:
        cutoff = time.time() - 600
        for state in [s for s, p in self._pending.items() if p.created < cutoff]:
            del self._pending[state]

    async def finish_login(self, code: str, state: str) -> str | None:
        """Trade the one-time code for tokens. Returns a new session id, or None."""
        pending = self._pending.pop(state, None)
        if pending is None:
            return None
        tokens = await self._token_request({
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": self.redirect_uri,
            "code_verifier": pending.verifier,
        })
        if not tokens or self._verifier.verify(tokens.get("access_token", "")) is None:
            return None
        session_id = secrets.token_urlsafe(32)
        self._sessions[session_id] = Session(
            access_token=tokens["access_token"],
            refresh_token=tokens.get("refresh_token", ""),
            id_token=tokens.get("id_token", ""),
        )
        return session_id

    async def _token_request(self, form: dict[str, str]) -> dict[str, Any] | None:
        form = {**form, "client_id": self._client_id}
        try:
            async with httpx.AsyncClient(timeout=10) as client:
                reply = await client.post(self._token_url, data=form)
            if reply.status_code != 200:
                log.warning("Keycloak token request failed: %s %s", reply.status_code,
                            reply.text[:300])
                return None
            return reply.json()
        except httpx.HTTPError as error:
            log.warning("could not reach Keycloak at %s: %s", self._token_url, error)
            return None

    # -- each request --------------------------------------------------

    async def caller(self, session_id: str | None) -> tuple[Caller, Session] | None:
        """Return the signed-in person for this session, or None if they must sign in."""
        session = self._sessions.get(session_id or "")
        if session is None:
            return None
        claims = self._verifier.verify(session.access_token)
        if claims is None and session.refresh_token:
            tokens = await self._token_request({
                "grant_type": "refresh_token", "refresh_token": session.refresh_token,
            })
            if tokens:
                session.access_token = tokens.get("access_token", "")
                session.refresh_token = tokens.get("refresh_token", session.refresh_token)
                claims = self._verifier.verify(session.access_token)
        if claims is None:
            self._sessions.pop(session_id or "", None)
            return None
        return caller_from_claims(claims, self._roles_client), session

    def end_session(self, session_id: str | None) -> str:
        """Forget the session and return the Keycloak sign-out address."""
        session = self._sessions.pop(session_id or "", None)
        params = {"client_id": self._client_id, "post_logout_redirect_uri": self._public_url + "/"}
        if session and session.id_token:
            params["id_token_hint"] = session.id_token
        return self._logout_url + "?" + urlencode(params)
