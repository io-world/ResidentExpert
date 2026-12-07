"""Tests for the web API the React app calls, with sign-in replaced by a stand-in."""

import pytest
from starlette.testclient import TestClient

from resident_expert.auth import Caller
from resident_expert.config import Settings
from resident_expert.server import build_app
from resident_expert.service import WikiService
from resident_expert.state import State
from resident_expert.web_auth import COOKIE, Session
from resident_expert.wiki_repo import WikiRepo

PEOPLE = {
    "maria": ["contributor"], "jon": ["approver"], "rita": ["reader"], "ada": ["admin"],
}


class FakeWebAuth:
    """Treats the cookie value as the user name. Stands in for Keycloak."""

    secure_cookie = False

    def __init__(self):
        self.sessions = {name: Session() for name in PEOPLE}

    async def caller(self, session_id):
        if session_id not in PEOPLE:
            return None
        return (Caller(session_id, session_id, frozenset(PEOPLE[session_id])),
                self.sessions[session_id])

    def start_login(self):
        return "http://keycloak.test/login"

    def end_session(self, session_id):
        return "http://keycloak.test/logout"


class ScriptedModel:
    def __init__(self):
        self.rating = ("Low", "scripted")
        self.body = "We met on Tuesday."
        self.page_type = "concept"

    def pick_pages(self, index, source):
        return []

    def ingest(self, schema, index, related, title, source):
        return [{"action": "create", "type": self.page_type, "title": title, "description": "d",
                 "topics": [], "aliases": [], "body": self.body}]

    def rate(self, rubric, changes):
        return self.rating


@pytest.fixture
def site(tmp_path):
    repo = WikiRepo(str(tmp_path / "wiki-repo"))
    repo.ensure_initialized()
    model = ScriptedModel()
    service = WikiService(repo, State(str(tmp_path / "s.sqlite3")), model)
    auth = FakeWebAuth()
    auth.service = service
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    (dist / "index.html").write_text("<!doctype html><div id=root></div>")
    (dist / "assets" / "app.js").write_text("console.log('app')")
    settings = Settings()
    settings.web_dist_dir = str(dist)
    app = build_app(settings, token_verifier=object(), service=service, web_auth=auth)
    with TestClient(app, base_url="http://localhost:8000", follow_redirects=False) as client:
        yield client, auth, model


class As:
    """Makes requests as one signed-in person, with their CSRF token."""

    def __init__(self, client, auth, name):
        self.client, self.name = client, name
        self.headers = {"X-CSRF-Token": auth.sessions[name].csrf}
        self.service = auth.service
        self.caller = Caller(name, name, frozenset(PEOPLE[name]))

    def propose(self, title, source_text):
        """Proposals come in through the AI tools, not the web app, so call the service."""
        return self.service.propose(self.caller, title, source_text)

    def get(self, path):
        self.client.cookies.set(COOKIE, self.name)
        return self.client.get(path)

    def post(self, path, body=None, headers=None):
        self.client.cookies.set(COOKIE, self.name)
        return self.client.post(path, json=body or {}, headers=self.headers if headers is None else headers)

    def put(self, path, body):
        self.client.cookies.set(COOKIE, self.name)
        return self.client.put(path, json=body, headers=self.headers)


def test_signed_out_gets_401_from_the_api_and_the_app_shell_still_loads(site):
    client, _auth, _model = site
    assert client.get("/api/me").status_code == 401
    assert client.get("/").status_code == 200 and "root" in client.get("/").text
    assert client.get("/approvals/3").status_code == 200  # any page address serves the app
    assert client.get("/assets/app.js").status_code == 200
    assert client.get("/api/nope").status_code == 404
    assert client.get("/login").headers["location"] == "http://keycloak.test/login"


def test_me_reports_roles_and_a_csrf_token(site):
    client, auth, _model = site
    me = As(client, auth, "jon").get("/api/me").json()
    assert me["name"] == "jon" and me["can_approve"] and not me["is_admin"]
    assert me["csrf"] == auth.sessions["jon"].csrf


def test_full_loop_through_the_api(site):
    client, auth, model = site
    maria, jon, rita = (As(client, auth, n) for n in ("maria", "jon", "rita"))
    model.rating = ("Medium", "changes how the team works")
    result = maria.propose("Intake steps", "New steps.")
    assert result["status"] == "waiting"

    waiting = jon.get("/api/approvals").json()["proposals"]
    assert waiting[0]["title"] == "Intake steps"
    view = jon.get(f"/api/approvals/{result['proposal_id']}").json()
    assert view["source"] == "New steps." and view["is_your_own"] is False
    assert view["changes"][0]["lines"] == [{"kind": "added", "text": "We met on Tuesday."}]
    assert jon.post(f"/api/approvals/{result['proposal_id']}/publish").json()["status"] == "live_verified"

    pages = rita.get("/api/pages").json()["pages"]
    assert pages[0]["title"] == "Intake steps" and pages[0]["status"] == "verified"
    page = rita.get(f"/api/page?path={pages[0]['path']}").json()
    assert page["body"] == "We met on Tuesday." and page["last_verified_by"] == "jon"


def test_low_change_goes_live_and_can_be_verified(site):
    client, auth, _model = site
    maria, jon = As(client, auth, "maria"), As(client, auth, "jon")
    result = maria.propose("Meeting notes", "We met.")
    assert result["status"] == "live_unverified"
    unverified = jon.get("/api/unverified").json()["pages"]
    assert unverified[0]["you_can_verify"] is True
    assert jon.post("/api/verify", {"path": unverified[0]["path"]}).json()["status"] == "verified"
    assert jon.get("/api/unverified").json()["pages"] == []
    assert jon.get("/api/home").json() == {"total_pages": 1, "waiting": 0,
                                           "unverified_pages": 0}


def test_changes_need_the_csrf_token(site):
    client, auth, _model = site
    maria, jon = As(client, auth, "maria"), As(client, auth, "jon")
    path = maria.propose("T", "S")["pages"][0]["path"]
    response = jon.post("/api/verify", {"path": path}, headers={})
    assert response.status_code == 403 and "expired" in response.json()["reason"]
    assert len(jon.get("/api/unverified").json()["pages"]) == 1


def test_roles_are_enforced(site):
    client, auth, _model = site
    rita, jon, maria = (As(client, auth, n) for n in ("rita", "jon", "maria"))
    assert rita.post("/api/propose", {"title": "T", "source_text": "S"}).status_code in (404, 405)
    assert maria.post("/api/verify", {"path": "concept/x.md"}).status_code == 403
    assert maria.get("/api/approvals").status_code == 403
    assert jon.get("/api/settings").status_code == 403
    assert jon.put("/api/settings", {"review_level": "cautious"}).status_code == 403
    assert rita.get("/api/audit").status_code == 403
    assert maria.get("/api/runs").status_code == 403
    assert maria.get("/api/report").status_code == 403
    assert jon.get("/api/report").json()["knowledge"]["pages"] >= 0
    assert jon.get("/api/runs").json() == {"runs": [], "lint_built": True}


def test_two_person_rule_through_the_api(site):
    client, auth, model = site
    jon = As(client, auth, "jon")
    model.rating = ("High", "big")
    proposal_id = jon.propose("T", "S")["proposal_id"]
    assert jon.get(f"/api/approvals/{proposal_id}").json()["is_your_own"] is True
    refused = jon.post(f"/api/approvals/{proposal_id}/publish")
    assert refused.status_code == 403 and "Two-person rule" in refused.json()["reason"]


def test_admin_can_change_settings(site):
    client, auth, _model = site
    ada = As(client, auth, "ada")
    saved = ada.put("/api/settings", {"review_level": "flexible", "review_before_publishing": False,
                                      "watch_words": ["refund", "SLA"]}).json()
    assert saved["settings"]["review_level"] == "flexible"
    assert saved["settings"]["review_before_publishing"] is False
    assert saved["settings"]["watch_words"] == ["refund", "SLA"]
    # The defaults stay available so the page can mark them.
    assert saved["defaults"]["review_level"] == "balanced"
    assert saved["defaults"]["review_before_publishing"] is True
    assert ada.put("/api/settings", {"review_level": "reckless"}).status_code == 403
    assert ada.put("/api/settings", {"made_up": 1}).status_code == 400
    assert [e["action"] for e in ada.get("/api/audit").json()["entries"]].count("setting_changed") == 3


def test_sign_out_returns_the_keycloak_address(site):
    client, auth, _model = site
    assert As(client, auth, "rita").post("/api/logout").json() == {
        "redirect": "http://keycloak.test/logout"}


def test_me_names_the_team(site):
    client, auth, _model = site
    me = As(client, auth, "rita").get("/api/me").json()
    assert me["team"] == "Support" and me["connection"] == "support-expert"
    assert me["sample"] == ""  # a real expert, not one filled from a sample pack


def test_lint_through_the_api(site):
    client, auth, _model = site
    maria, jon, ada = (As(client, auth, n) for n in ("maria", "jon", "ada"))
    maria.propose("Refunds", "Text.")
    maria.propose("Steps", "Text.")
    assert maria.get("/api/lint").status_code == 403
    assert maria.post("/api/lint/run").status_code == 403
    report = ada.post("/api/lint/run").json()
    assert [f["kind"] for f in report["findings"]] == ["orphan", "orphan"]
    assert report["last_deep"]["started_by"] == "ada" and report["deep_lint_schedule"] == "weekly"
    assert len(report["check_first"]) == 2
    finding = report["findings"][0]["id"]
    assert ada.post(f"/api/lint/{finding}/dismiss", {"reason": "Fine."}).status_code == 403
    assert jon.post(f"/api/lint/{finding}/dismiss", {"reason": ""}).status_code == 403
    after = jon.post(f"/api/lint/{finding}/dismiss", {"reason": "Stands alone."}).json()
    assert len(after["findings"]) == 1
    assert ada.put("/api/settings", {"deep_lint_schedule": "monthly", "quick_lint": False}
                   ).json()["settings"]["deep_lint_schedule"] == "monthly"
    assert ada.put("/api/settings", {"deep_lint_schedule": "hourly"}).status_code == 403
