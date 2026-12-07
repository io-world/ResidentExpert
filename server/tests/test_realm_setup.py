"""Tests for the realm file written for an installation."""

import json
import pathlib

import pytest

from resident_expert.realm_setup import RealmError, build_realm, main

TEMPLATE = json.loads(
    (pathlib.Path(__file__).resolve().parents[2] / "keycloak" / "realm.json").read_text()
)
URL = "https://support.example.com"
PASSWORD = "a-password-only-i-know"


def test_the_template_in_the_repository_holds_no_passwords():
    assert all(not user.get("credentials") for user in TEMPLATE["users"])
    assert '"value"' not in json.dumps([u.get("credentials") for u in TEMPLATE["users"]])


def test_addresses_point_at_the_installations_address():
    text = json.dumps(build_realm(TEMPLATE, URL, PASSWORD))
    assert "https://localhost" not in text
    assert f"{URL}/mcp" in text and f"{URL}/auth/callback" in text


def test_one_machine_keeps_the_localhost_address():
    text = json.dumps(build_realm(TEMPLATE, "https://localhost", PASSWORD))
    assert "https://localhost/mcp" in text and "https://localhost/auth/callback" in text


def test_ai_client_callback_stays_on_the_users_own_machine():
    realm = build_realm(TEMPLATE, URL, PASSWORD)
    client = next(c for c in realm["clients"] if c["clientId"] == "claude-code")
    assert "http://localhost:9876/callback" in client["redirectUris"]


def test_every_test_user_gets_the_installations_password():
    realm = build_realm(TEMPLATE, URL, PASSWORD)
    assert {c["value"] for u in realm["users"] for c in u["credentials"]} == {PASSWORD}
    assert len(realm["users"]) == len(TEMPLATE["users"]) == 5


def test_the_template_is_left_alone():
    snapshot = json.dumps(TEMPLATE)
    build_realm(TEMPLATE, URL, PASSWORD)
    assert json.dumps(TEMPLATE) == snapshot


@pytest.mark.parametrize("url, password", [
    ("http://support.example.com", PASSWORD),  # not https
    ("", PASSWORD),                            # no address
    ("https://", PASSWORD),                    # RE_HOST_NAME left empty
    (URL, "short"),                            # too short
    (URL, ""),                                 # not set
])
def test_refuses_unsafe_settings(url, password):
    with pytest.raises(RealmError):
        build_realm(TEMPLATE, url, password)


def test_command_writes_the_file_and_fails_loudly(tmp_path, monkeypatch, capsys):
    source = tmp_path / "in.json"
    source.write_text(json.dumps(TEMPLATE))
    target = tmp_path / "out.json"
    monkeypatch.setenv("RE_PUBLIC_URL", URL)
    monkeypatch.delenv("RE_TEST_PASSWORD", raising=False)
    assert main(["prog", str(source), str(target)]) == 1 and not target.exists()
    assert "did not start" in capsys.readouterr().out
    monkeypatch.setenv("RE_TEST_PASSWORD", PASSWORD)
    assert main(["prog", str(source), str(target)]) == 0
    assert PASSWORD not in capsys.readouterr().out
    assert json.loads(target.read_text())["realm"] == "residentexpert"
