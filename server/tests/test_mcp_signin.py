"""Tests for what an AI client is told when it connects, and which tokens get through."""

import pytest
from mcp.server.auth.provider import AccessToken
from starlette.testclient import TestClient

from resident_expert.config import Settings
from resident_expert.model import StubModel
from resident_expert.server import build_app
from resident_expert.service import WikiService
from resident_expert.state import State
from resident_expert.wiki_repo import WikiRepo

CLAIMS = {"sub": "u1", "preferred_username": "maria",
          "resource_access": {"resident-expert-wiki": {"roles": ["contributor"]}}}


class FakeVerifier:
    """Accepts two made-up tokens: one signed in with the right scope, one without it."""

    async def verify_token(self, token):
        scopes = {"good": ["openid", "profile"], "no-openid": ["profile"]}.get(token)
        if scopes is None:
            return None
        return AccessToken(token=token, client_id="claude-code", scopes=scopes,
                           resource="http://localhost:8000/mcp", subject="u1", claims=CLAIMS)


@pytest.fixture
def client(tmp_path):
    repo = WikiRepo(str(tmp_path / "wiki-repo"))
    repo.ensure_initialized()
    service = WikiService(repo, State(str(tmp_path / "s.sqlite3")), StubModel())
    app = build_app(Settings(), token_verifier=FakeVerifier(), service=service, web_auth=object())
    with TestClient(app, base_url="http://localhost:8000") as test_client:
        yield test_client


def call(client, token=None, method="tools/list"):
    headers = {"Content-Type": "application/json", "Accept": "application/json, text/event-stream"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return client.post("/mcp", headers=headers,
                       json={"jsonrpc": "2.0", "id": 1, "method": method, "params": {}})


def test_the_server_tells_clients_which_scope_to_ask_for(client):
    meta = client.get("/.well-known/oauth-protected-resource/mcp").json()
    assert meta["scopes_supported"] == ["openid"]
    assert meta["resource"] == "http://localhost:8000/mcp"
    assert meta["authorization_servers"] == ["http://localhost:8080/realms/residentexpert"]


def test_no_token_is_refused_and_pointed_at_the_sign_in_details(client):
    response = call(client)
    assert response.status_code == 401
    assert "oauth-protected-resource" in response.headers["www-authenticate"]


def test_a_signed_in_client_sees_the_renamed_tools(client):
    response = call(client, "good")
    assert response.status_code == 200
    names = {tool["name"] for tool in response.json()["result"]["tools"]}
    assert {"propose", "page_index", "read_page", "review", "publish", "reject",
            "health_check_findings", "run_health_check"} <= names
    assert not {"wiki_index", "lint_findings", "run_lint"} & names


def test_a_token_without_the_sign_in_scope_is_refused(client):
    assert call(client, "no-openid").status_code == 403
    assert call(client, "made-up").status_code == 401
