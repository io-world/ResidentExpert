"""The MCP server: every skill is delivered as a tool.

Each tool finds out who is calling from the verified token, then hands the
work to WikiService, which checks the caller's role. Nothing here trusts the
AI client to restrict anything.
"""

from __future__ import annotations

import logging
import os
import threading
import time
from typing import Any

from mcp.server.auth.middleware.auth_context import get_access_token
from mcp.server.auth.provider import AccessToken
from mcp.server.auth.settings import AuthSettings
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from .auth import Caller, KeycloakVerifier, PermissionDenied, caller_from_claims
from .config import Settings
from .model import build_model
from .ready import announce_when_ready
from .sample import load_sample, loaded_pack
from .service import NotAllowed, WikiService
from .state import State
from .web_api import WebAPI
from .web_auth import WebAuth
from .wiki_repo import WikiRepo

INSTRUCTIONS = """This is {team}'s expert: the knowledge the {team} team has agreed on, checked by a
second person where it matters. It is a ResidentExpert, shared by the whole team.

It is separate from any personal notes, personal wiki, or "brain" the user keeps. Use these
tools when the user asks {team}, proposes something to {team}, or names the team's expert.
Never put the user's personal notes here unless they ask to propose them, and never copy this
team's pages into the user's personal notes.

Ask: to answer a question from {team}, start with page_index, then list_pages and read_page.
Every page comes back labeled verified or unverified: say so when you rely on an unverified
page. Pass verified_only=true when the answer will reach a customer.

Propose: to add knowledge, call propose with a title and the source text. The server writes
the page changes, checks them, and says whether they are live or waiting.

The words, used the same way everywhere:
- A proposal is waiting (not live, nobody can read it yet), live, rejected, or withdrawn.
- A live page is verified (a second person has checked it) or unverified (not yet).
- Every change gets a second person once: before it goes live (publish or reject a waiting
  change; it goes live verified) or after (verify a live, unverified page). The review level
  decides which. Say "waiting" and "live", not "held", "pending" or "approved".

To check (approvers): approval_list shows what is waiting, with review, publish and reject;
unverified_list shows live pages nobody has checked, with verify.

Health check: approvers and admins use health_check_findings and run_health_check."""


# The sign-in scope an AI client must ask for. What a person may do comes from their
# roles, never from scopes; this only keeps the sign-in request one Keycloak accepts.
SIGN_IN_SCOPES = ("openid",)


class TokenVerifier:
    """Adapts KeycloakVerifier to the interface the MCP library expects."""

    def __init__(self, verifier: KeycloakVerifier, resource_url: str):
        self._verifier = verifier
        self._resource_url = resource_url

    async def verify_token(self, token: str) -> AccessToken | None:
        claims = self._verifier.verify(token)
        if claims is None:
            return None
        return AccessToken(
            token=token,
            client_id=str(claims.get("azp", "")),
            scopes=str(claims.get("scope", "")).split(),
            expires_at=claims.get("exp"),
            resource=self._resource_url,
            subject=claims.get("sub"),
            claims=claims,
        )


def build_service(settings: Settings) -> WikiService:
    os.makedirs(settings.data_dir, exist_ok=True)
    repo = WikiRepo(settings.wiki_dir)
    repo.ensure_initialized()
    state = State(settings.db_path)
    model = build_model(settings.model_provider, settings.model_api_key,
                        settings.model_name, settings.model_base_url)
    return WikiService(repo, state, model)


def build_mcp(service: WikiService, settings: Settings, token_verifier: Any) -> MCPServer:
    mcp = MCPServer(
        name=settings.connection_name,
        instructions=INSTRUCTIONS.format(team=settings.team_name),
        token_verifier=token_verifier,
        auth=AuthSettings(
            issuer_url=settings.issuer_url,
            resource_server_url=settings.resource_url,
            validate_token_resource=True,
            # Tell AI clients exactly which sign-in scope to ask for. Without this they
            # fall back to asking for every scope Keycloak advertises, including two
            # (service_account, kc-admin-api) that Keycloak refuses to a person's login,
            # and the sign-in fails before the login page appears.
            required_scopes=list(SIGN_IN_SCOPES),
        ),
    )

    def caller() -> Caller:
        token = get_access_token()
        if token is None or not token.claims:
            raise PermissionDenied("No valid login. Connect through Keycloak first.")
        return caller_from_claims(token.claims, settings.roles_client)

    def run(action):
        """Turn the loop's own refusals into a plain message for the AI client."""
        try:
            return action()
        except (PermissionDenied, NotAllowed) as refusal:
            return {"refused": True, "reason": str(refusal)}

    @mcp.tool()
    def whoami() -> dict[str, Any]:
        """Report who is logged in and what their role allows."""
        return run(lambda: service.whoami(caller()))

    @mcp.tool()
    def page_index() -> dict[str, Any]:
        """Ask: show the team's page folders and how many pages each holds. Call this first
        when answering a question from the team's expert."""
        return run(lambda: service.wiki_index(caller()))

    @mcp.tool()
    def list_pages(page_type: str = "", verified_only: bool = False) -> Any:
        """Ask: list the team's pages with their one-line descriptions and verified or
        unverified status.

        page_type narrows to one type (entity, concept, procedure, decision, source).
        verified_only leaves out pages no second person has checked."""
        return run(lambda: service.list_pages(caller(), page_type, verified_only))

    @mcp.tool()
    def read_page(path: str, verified_only: bool = False) -> dict[str, Any]:
        """Ask: read one of the team's pages by its path, with its sources and verified or
        unverified status."""
        return run(lambda: service.read_page(caller(), path, verified_only))

    @mcp.tool()
    def propose(title: str, source_text: str) -> dict[str, Any]:
        """Propose: hand the team's expert a source or correction. The server drafts the page changes, checks them,
        and tells you whether they went live or are waiting for a second person."""
        return run(lambda: service.propose(caller(), title, source_text))

    @mcp.tool()
    def my_proposals() -> Any:
        """List your own proposals: waiting, live (with whether its pages are verified),
        rejected, or withdrawn."""
        return run(lambda: service.my_proposals(caller()))

    @mcp.tool()
    def withdraw(proposal_id: int) -> dict[str, Any]:
        """Withdraw one of your own proposals that is still waiting."""
        return run(lambda: service.withdraw(caller(), proposal_id))

    @mcp.tool()
    def approval_list() -> Any:
        """Approvers: list the proposals waiting to go live."""
        return run(lambda: service.approval_list(caller()))

    @mcp.tool()
    def review(proposal_id: int) -> dict[str, Any]:
        """Approvers: see a proposal's changes view, each page before and after, beside
        its source."""
        return run(lambda: service.review(caller(), proposal_id))

    @mcp.tool()
    def publish(proposal_id: int) -> dict[str, Any]:
        """Approvers: publish a waiting proposal you have reviewed. It goes live verified.
        You cannot publish your own."""
        return run(lambda: service.publish(caller(), proposal_id))

    @mcp.tool()
    def reject(proposal_id: int, reason: str) -> dict[str, Any]:
        """Approvers: reject a waiting proposal, with a reason. It never goes live."""
        return run(lambda: service.reject(caller(), proposal_id, reason))

    @mcp.tool()
    def unverified_list() -> Any:
        """Approvers: list pages with live content no second person has checked."""
        return run(lambda: service.unverified_list(caller()))

    @mcp.tool()
    def verify(path: str) -> dict[str, Any]:
        """Approvers: mark a page verified. You cannot verify your own changes."""
        return run(lambda: service.verify(caller(), path))

    @mcp.tool()
    def get_settings() -> dict[str, Any]:
        """Admins: show the review switch, review level, critical page types and rules."""
        return run(lambda: service.get_settings(caller()))

    @mcp.tool()
    def update_setting(key: str, value: Any) -> dict[str, Any]:
        """Admins: change one setting. Keys: review_before_publishing (true/false),
        review_level (cautious, balanced, flexible), critical_types, watch_words,
        max_pages_touched, rubric_prompt, quick_lint (the quick health check, true/false),
        deep_lint_schedule (how often the full health check runs: off, daily, weekly,
        monthly), stale_after_days."""
        return run(lambda: service.update_setting(caller(), key, value))

    @mcp.tool()
    def audit_trail(limit: int = 50) -> Any:
        """Approvers and admins: the most recent recorded actions."""
        return run(lambda: service.audit_trail(caller(), limit))

    @mcp.tool()
    def health_check_findings() -> dict[str, Any]:
        """Approvers and admins: what the health check has found, when the quick and full
        health checks last ran, and which unverified pages to check first."""
        return run(lambda: service.lint_report(caller()))

    @mcp.tool()
    def run_health_check() -> dict[str, Any]:
        """Approvers and admins: run a full health check across every page now. The quick
        health check runs by itself after each publish."""
        return run(lambda: service.run_lint(caller()))

    @mcp.tool()
    def dismiss_finding(finding_id: int, reason: str) -> dict[str, Any]:
        """Approvers: mark a health check finding as not a problem. A reason is required."""
        return run(lambda: service.dismiss_finding(caller(), finding_id, reason))

    @mcp.tool()
    def run_log(limit: int = 50) -> dict[str, Any]:
        """Approvers and admins: when the server last ran ingest and the health check, and what
        came out."""
        return run(lambda: service.run_log(caller(), limit))

    return mcp


def start_lint_timer(service: WikiService, every_seconds: float = 600.0) -> threading.Thread:
    """Checks every few minutes whether a scheduled deep lint is due, and runs it if so.

    The schedule itself is an admin setting, read fresh each time, so changing it
    needs no restart.
    """
    log = logging.getLogger("resident_expert.lint")

    def watch() -> None:
        while True:
            time.sleep(every_seconds)
            try:
                result = service.run_scheduled_lint()
                if result is not None:
                    log.info("scheduled deep lint ran: %s open finding(s)", result["open"])
            except Exception as error:  # the run log already holds the failed run
                log.warning("scheduled deep lint failed: %s", error)

    thread = threading.Thread(target=watch, name="lint-timer", daemon=True)
    thread.start()
    return thread


def load_sample_if_asked(service: WikiService, settings: Settings) -> None:
    """Fill an empty expert from the sample pack named in the settings, if there is one."""
    if not settings.sample_dir:
        return
    try:
        if load_sample(service, settings.sample_dir, settings.data_dir):
            print(f"Loaded the {settings.sample} sample: people, pages and their history.",
                  flush=True)
    except Exception as error:  # a bad pack must not stop the expert from starting
        logging.getLogger("resident_expert.sample").error("The sample did not load: %s", error)
        print(f"The sample did not load: {error}", flush=True)


def build_app(settings: Settings | None = None, token_verifier: Any = None,
              service: WikiService | None = None, web_auth: Any = None):
    settings = settings or Settings()
    service = service or build_service(settings)
    keycloak = KeycloakVerifier(settings.jwks_url, settings.issuer_url, settings.resource_url)
    if token_verifier is None:
        token_verifier = TokenVerifier(keycloak, settings.resource_url)
    if web_auth is None:
        web_auth = WebAuth(
            verifier=keycloak, roles_client=settings.roles_client,
            client_id=settings.web_client, public_url=settings.public_url,
            issuer_url=settings.issuer_url, internal_issuer_url=settings.internal_issuer_url,
        )
    mcp = build_mcp(service, settings, token_verifier)
    allowed = os.environ.get("RESIDENTEXPERT_ALLOWED_HOSTS", "localhost:*,127.0.0.1:*").split(",")
    app = mcp.streamable_http_app(
        stateless_http=True,
        json_response=True,
        host=settings.host,
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=[h.strip() for h in allowed if h.strip()],
        ),
    )
    # The web API and the built React app are served by the same app, beside the MCP endpoint.
    app.router.routes.extend(
        WebAPI(service, web_auth, settings.web_dist_dir, settings.team_name,
               settings.connection_name, sample=loaded_pack(settings.data_dir)).routes())
    return app


def main() -> None:
    import uvicorn

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    settings = Settings()
    service = build_service(settings)
    load_sample_if_asked(service, settings)
    announce_when_ready(settings)
    start_lint_timer(service)
    uvicorn.run(build_app(settings, service=service), host=settings.host, port=settings.port)


if __name__ == "__main__":
    main()
