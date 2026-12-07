"""Tests for the report: token counts from the model, and where the knowledge stands."""

from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest

from resident_expert import model as model_module
from resident_expert.auth import Caller, PermissionDenied
from resident_expert.model import AnthropicModel, StubModel
from resident_expert.service import WikiService
from resident_expert.state import State
from resident_expert.wiki_repo import WikiRepo


def person(name, *roles):
    return Caller(user_id=name, name=name, roles=frozenset(roles))


MARIA, JON, ADA, RITA = (person("maria", "contributor"), person("jon", "approver"),
                         person("ada", "admin"), person("rita", "reader"))


class FakeClient:
    """Stands in for the provider. Every call reports 100 tokens read and 20 written."""

    def __init__(self):
        self.messages = self

    def create(self, **request):
        system = request["system"]
        if system == model_module.PICK_SYSTEM:
            text = '{"page_ids": []}'
        elif system == model_module.INGEST_SYSTEM:
            text = ('{"changes": [{"action": "create", "type": "concept", "title": "Refunds", '
                    '"description": "d", "topics": [], "aliases": [], "body": "Text."}]}')
        elif system == model_module.LINT_SYSTEM:
            text = '{"findings": []}'
        else:
            text = '{"rating": "Low", "reason": "Routine."}'
        return SimpleNamespace(
            content=[SimpleNamespace(type="text", text=text)],
            usage=SimpleNamespace(input_tokens=90, cache_read_input_tokens=10, output_tokens=20))


def real_model():
    model = AnthropicModel.__new__(AnthropicModel)
    model._client, model._model, model.label, model.on_usage = FakeClient(), "test-model", "test-model", None
    return model


@pytest.fixture
def wiki(tmp_path):
    def build(model):
        repo = WikiRepo(str(tmp_path / "wiki-repo"))
        repo.ensure_initialized()
        return WikiService(repo, State(str(tmp_path / "state.sqlite3")), model)
    return build


def test_every_model_call_is_counted_by_purpose(wiki):
    service = wiki(real_model())
    service.update_setting(ADA, "quick_lint", False)
    service.propose(MARIA, "Refund policy", "Refunds take 30 days.")
    report = service.report(ADA)
    assert report["counts_tokens"] is True and report["model"] == "test-model"
    by_purpose = {row["name"]: row for row in report["tokens"]["by_purpose"]}
    assert set(by_purpose) == {"Finding related pages", "Writing page changes", "Rating a change"}
    assert by_purpose["Writing page changes"]["input_tokens"] == 100  # cached text counts too
    assert by_purpose["Writing page changes"]["output_tokens"] == 20
    today = report["tokens"]["periods"][0]
    assert today == {"name": "Today", "calls": 3, "input_tokens": 300, "output_tokens": 60}
    assert report["tokens"]["by_model"] == [
        {"name": "test-model", "calls": 3, "input_tokens": 300, "output_tokens": 60}]


def test_the_health_check_counts_its_own_tokens(wiki):
    service = wiki(real_model())
    service.propose(MARIA, "Refund policy", "Refunds take 30 days.")
    service.run_lint(JON)
    purposes = [row["name"] for row in service.report(JON)["tokens"]["by_purpose"]]
    assert "Health check" in purposes


def test_periods_only_count_what_falls_inside_them(wiki):
    service = wiki(real_model())
    service.propose(MARIA, "Refund policy", "Refunds take 30 days.")
    later = datetime.now(timezone.utc) + timedelta(days=10)
    periods = {p["name"]: p["calls"] for p in service.report(ADA, at=later)["tokens"]["periods"]}
    assert periods["Today"] == 0 and periods["Last 7 days"] == 0
    assert periods["Last 30 days"] > 0 and periods["All time"] > 0


def test_the_stand_in_model_spends_nothing_and_the_report_says_so(wiki):
    service = wiki(StubModel())
    service.propose(MARIA, "Notes", "We met.")
    report = service.report(ADA)
    assert report["counts_tokens"] is False and report["model"] == "stand-in model"
    assert report["tokens"]["periods"][-1]["calls"] == 0
    assert report["knowledge"]["pages"] == 1 and report["knowledge"]["unverified"] == 1
    assert report["knowledge"]["live"] == 1


def test_a_broken_counter_never_breaks_a_proposal(wiki):
    model = real_model()
    service = wiki(model)

    def broken(*args):
        raise RuntimeError("database is locked")

    model.on_usage = broken
    assert service.propose(MARIA, "Refund policy", "Refunds take 30 days.")["status"]


def test_the_report_needs_an_approver_or_admin(wiki):
    service = wiki(StubModel())
    for outsider in (RITA, MARIA):
        with pytest.raises(PermissionDenied):
            service.report(outsider)
