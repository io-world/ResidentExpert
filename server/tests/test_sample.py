"""Tests for loading the sample pack into an empty expert."""

import pathlib

import pytest

from resident_expert.auth import Caller
from resident_expert.model import StubModel
from resident_expert.sample import SampleError, load_sample, loaded_pack, read_pack
from resident_expert.service import WikiService
from resident_expert.state import State
from resident_expert.wiki_repo import WikiRepo

PACK = str(pathlib.Path(__file__).resolve().parents[2] / "samples" / "support")
PEOPLE = {p["username"]: Caller(p["id"], p["username"], frozenset(p["roles"]))
          for p in read_pack(PACK)["people"]}


@pytest.fixture
def expert(tmp_path):
    repo = WikiRepo(str(tmp_path / "wiki-repo"))
    repo.ensure_initialized()
    service = WikiService(repo, State(str(tmp_path / "state.sqlite3")), StubModel())
    service.data_dir = str(tmp_path)
    return service


def test_a_blank_expert_stays_blank(expert):
    assert loaded_pack(expert.data_dir) == ""
    assert expert.list_pages(PEOPLE["rita"]) == []


def test_the_sample_fills_every_screen(expert):
    assert load_sample(expert, PACK, expert.data_dir) is True
    assert loaded_pack(expert.data_dir) == "support"
    jon, maria, ada = PEOPLE["jon"], PEOPLE["maria"], PEOPLE["ada"]

    pages = {p["title"]: p["status"] for p in expert.list_pages(PEOPLE["rita"])}
    assert len(pages) == 12
    assert pages["Issuing a refund"] == "verified"
    assert sorted(t for t, s in pages.items() if s == "unverified") == [
        "Known issue: duplicate charge on payment retry",
        "Refund questions customers ask", "Tone and wording"]

    # Review has both sections filled.
    waiting = {p["title"]: p["rules_fired"] for p in expert.approval_list(jon)}
    assert set(waiting) == {"Refund limit change request",
                            "Forwarded customer email about a late order"}
    assert any("instruction scan" in rule
               for rule in waiting["Forwarded customer email about a late order"])
    assert len(expert.unverified_list(jon)) == 3

    # The history belongs to the sample people, by their sign-in ids.
    mine = {p["title"]: p["status"] for p in expert.my_proposals(maria)}
    assert mine["Idea: close stale tickets without a reply"] == "rejected"
    assert mine["Refund limit change request"] == "waiting"
    assert mine["Tuesday sync"] == "live"

    kinds = {f["kind"] for f in expert.lint_report(jon)["findings"]}
    assert {"contradiction", "missing_page", "orphan"} <= kinds
    assert expert.get_settings(ada)["watch_words"] == ["chargeback", "legal"]
    assert len(expert.audit_trail(ada, 200)) >= 25
    assert expert.run_log(jon)["runs"]


def test_the_waiting_change_can_still_be_published_by_hand(expert):
    load_sample(expert, PACK, expert.data_dir)
    proposal = next(p for p in expert.approval_list(PEOPLE["jon"])
                    if p["title"] == "Refund limit change request")
    assert expert.publish(PEOPLE["jon"], proposal["proposal_id"])["status"] == "live_verified"
    page = expert.read_page(PEOPLE["rita"], "wiki/procedures/issuing-a-refund.md")
    assert "Up to 100 dollars" in page["body"] and page["status"] == "verified"


def test_it_loads_once_and_puts_the_real_model_back(expert):
    real = expert.model
    assert load_sample(expert, PACK, expert.data_dir) is True
    assert expert.model is real
    assert load_sample(expert, PACK, expert.data_dir) is False


def test_it_never_loads_over_existing_knowledge(expert):
    expert.propose(PEOPLE["maria"], "A real note", "Something the real team knows.")
    assert load_sample(expert, PACK, expert.data_dir) is False
    assert loaded_pack(expert.data_dir) == ""


def test_a_pack_that_does_not_behave_as_written_fails_loudly(expert, tmp_path):
    import json, shutil
    broken = tmp_path / "broken"
    shutil.copytree(PACK, broken)
    pack = json.loads((broken / "pack.json").read_text())
    first = next(step for step in pack["steps"] if step["do"] == "propose")
    first["expect"] = "waiting"
    (broken / "pack.json").write_text(json.dumps(pack))
    real = expert.model
    with pytest.raises(SampleError):
        load_sample(expert, str(broken), expert.data_dir)
    assert expert.model is real and loaded_pack(expert.data_dir) == ""
