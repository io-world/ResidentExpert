"""Tests for the "ready" message printed in the terminal."""

from resident_expert.config import Settings
from resident_expert.ready import announce_when_ready, banner


def test_banner_lists_the_addresses():
    text = banner(Settings())
    assert "ResidentExpert is ready." in text
    assert "http://localhost:8000" in text and "http://localhost:8000/mcp" in text
    assert "http://localhost:8080/admin  (this machine only)" in text


def test_banner_in_network_mode_keeps_the_admin_console_local():
    settings = Settings(public_url="https://mac.local", resource_url="https://mac.local/mcp",
                        issuer_url="https://mac.local:8443/realms/residentexpert")
    text = banner(settings)
    assert "https://mac.local/mcp" in text
    assert "http://localhost:8080/admin  (this machine only)" in text
    assert "https://mac.local:8443/admin" not in text


def test_says_ready_only_once_both_parts_answer():
    keycloak = iter([False, False, True])
    said = []
    thread = announce_when_ready(Settings(), wiki_up=lambda: True, keycloak_up=lambda: next(keycloak),
                                 say=said.append, pause=0)
    thread.join(timeout=5)
    assert len(said) == 1 and "ResidentExpert is ready." in said[0]


def test_warns_once_when_keycloak_is_slow():
    keycloak = iter([False, False, False, True])
    said = []
    thread = announce_when_ready(Settings(), wiki_up=lambda: True, keycloak_up=lambda: next(keycloak),
                                 say=said.append, pause=0.01, slow_after=0)
    thread.join(timeout=5)
    assert len(said) == 2 and "Still waiting for Keycloak" in said[0] and "is ready" in said[1]
