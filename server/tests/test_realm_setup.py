"""Tests for the realm file written for an installation."""

import json
import pathlib

import pytest

from resident_expert.realm_setup import RealmError, build_realm, main
from resident_expert.sample import sample_people

ROOT = pathlib.Path(__file__).resolve().parents[2]
TEMPLATE = json.loads((ROOT / "keycloak" / "realm.json").read_text())
PEOPLE = sample_people(str(ROOT / "samples" / "support"))
URL = "https://support.example.com"
PASSWORD = "a-password-only-i-know"
SAMPLE_PASSWORD = "another-one-for-the-sample"


def blank(**changes):
    args = dict(public_url=URL, first_admin="randy", first_admin_password=PASSWORD)
    args.update(changes)
    return build_realm(TEMPLATE, **args)


def test_the_template_in_the_repository_holds_no_people_and_no_passwords():
    assert TEMPLATE["users"] == []
    assert "credentials" not in json.dumps(TEMPLATE)


def test_addresses_point_at_the_installations_address():
    text = json.dumps(blank())
    assert "https://localhost" not in text
    assert f"{URL}/mcp" in text and f"{URL}/auth/callback" in text


def test_one_machine_keeps_the_localhost_address():
    text = json.dumps(blank(public_url="https://localhost"))
    assert "https://localhost/mcp" in text and "https://localhost/auth/callback" in text


def test_ai_client_callback_stays_on_the_users_own_machine():
    client = next(c for c in blank()["clients"] if c["clientId"] == "claude-code")
    assert "http://localhost:9876/callback" in client["redirectUris"]


def test_a_blank_expert_starts_with_only_the_first_admin():
    users = blank()["users"]
    assert [u["username"] for u in users] == ["randy"]
    assert users[0]["groups"] == ["/Admins", "/Approvers"]
    assert users[0]["credentials"][0]["value"] == PASSWORD


def test_the_sample_adds_its_people_with_the_sample_password_and_fixed_ids():
    users = blank(people=PEOPLE, sample_password=SAMPLE_PASSWORD)["users"]
    assert [u["username"] for u in users] == ["randy", "maria", "jon", "sam", "rita", "ada"]
    sample = users[1:]
    assert {u["credentials"][0]["value"] for u in sample} == {SAMPLE_PASSWORD}
    assert [u["id"] for u in sample] == [p["id"] for p in PEOPLE]
    assert {u["username"]: u["groups"] for u in sample}["sam"] == ["/Senior approvers"]
    assert users[0]["credentials"][0]["value"] == PASSWORD  # the admin keeps their own


def test_the_template_is_left_alone():
    snapshot = json.dumps(TEMPLATE)
    blank(people=PEOPLE, sample_password=SAMPLE_PASSWORD)
    assert json.dumps(TEMPLATE) == snapshot


@pytest.mark.parametrize("changes", [
    {"public_url": "http://support.example.com"},   # not https
    {"public_url": ""},                              # no address
    {"public_url": "https://"},                      # RESIDENTEXPERT_HOST_NAME left empty
    {"first_admin": ""},                             # no first admin
    {"first_admin": "Randy Hesse"},                  # not a user name
    {"first_admin_password": "short"},
    {"first_admin_password": ""},
    {"people": PEOPLE, "sample_password": ""},       # sample without its password
    {"people": PEOPLE, "sample_password": "short"},
    {"first_admin": "maria", "people": PEOPLE, "sample_password": SAMPLE_PASSWORD},  # name clash
])
def test_refuses_unsafe_settings(changes):
    with pytest.raises(RealmError):
        blank(**changes)


def test_command_writes_the_file_and_fails_loudly(tmp_path, monkeypatch, capsys):
    source = tmp_path / "in.json"
    source.write_text(json.dumps(TEMPLATE))
    target = tmp_path / "out.json"
    for name in ("RESIDENTEXPERT_SAMPLE", "RESIDENTEXPERT_SAMPLE_PASSWORD", "RESIDENTEXPERT_FIRST_ADMIN_PASSWORD"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("RESIDENTEXPERT_PUBLIC_URL", URL)
    monkeypatch.setenv("RESIDENTEXPERT_FIRST_ADMIN", "randy")
    monkeypatch.setenv("RESIDENTEXPERT_SAMPLES_DIR", str(ROOT / "samples"))
    assert main(["prog", str(source), str(target)]) == 1 and not target.exists()
    assert "did not start" in capsys.readouterr().out

    monkeypatch.setenv("RESIDENTEXPERT_FIRST_ADMIN_PASSWORD", PASSWORD)
    assert main(["prog", str(source), str(target)]) == 0
    out = capsys.readouterr().out
    assert PASSWORD not in out and "a blank expert" in out
    assert [u["username"] for u in json.loads(target.read_text())["users"]] == ["randy"]

    monkeypatch.setenv("RESIDENTEXPERT_SAMPLE", "support")
    assert main(["prog", str(source), str(target)]) == 1       # no sample password yet
    monkeypatch.setenv("RESIDENTEXPERT_SAMPLE_PASSWORD", SAMPLE_PASSWORD)
    assert main(["prog", str(source), str(target)]) == 0
    assert len(json.loads(target.read_text())["users"]) == 6
    monkeypatch.setenv("RESIDENTEXPERT_SAMPLE", "no-such-pack")
    assert main(["prog", str(source), str(target)]) == 1
