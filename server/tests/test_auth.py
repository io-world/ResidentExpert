"""Tests for token checking, using a locally generated signing key."""

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from resident_expert.auth import KeycloakVerifier, caller_from_claims

ISSUER = "http://localhost:8080/realms/residentexpert"
AUDIENCE = "http://localhost:8000/mcp"


@pytest.fixture
def signer(monkeypatch):
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    jwk.update(kid="test-key", use="sig", alg="RS256")
    body = json.dumps({"keys": [jwk]}).encode()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    # A stand-in for Keycloak's key endpoint, on this machine only.
    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setenv("NO_PROXY", "127.0.0.1,localhost")
    monkeypatch.setenv("no_proxy", "127.0.0.1,localhost")
    jwks_url = f"http://127.0.0.1:{server.server_port}/certs"

    def sign(**overrides):
        claims = {
            "iss": ISSUER, "aud": [AUDIENCE, "account"], "sub": "user-1",
            "exp": int(time.time()) + 300, "preferred_username": "maria",
            "resource_access": {"resident-expert-wiki": {"roles": ["contributor"]}},
        }
        claims.update(overrides)
        return jwt.encode(claims, key, algorithm="RS256", headers={"kid": "test-key"})

    yield KeycloakVerifier(jwks_url, ISSUER, AUDIENCE), sign
    server.shutdown()


def test_valid_token_gives_a_caller_with_roles(signer):
    verifier, sign = signer
    claims = verifier.verify(sign())
    caller = caller_from_claims(claims, "resident-expert-wiki")
    assert caller.name == "maria" and caller.has("contributor") and not caller.has("approver")


def test_token_for_another_service_is_refused(signer):
    verifier, sign = signer
    assert verifier.verify(sign(aud=["some-other-service"])) is None


def test_token_from_another_issuer_is_refused(signer):
    verifier, sign = signer
    assert verifier.verify(sign(iss="http://evil.example/realms/x")) is None


def test_expired_token_is_refused(signer):
    verifier, sign = signer
    assert verifier.verify(sign(exp=int(time.time()) - 10)) is None


def test_token_signed_by_another_key_is_refused(signer):
    verifier, _sign = signer
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode({"iss": ISSUER, "aud": AUDIENCE, "sub": "x",
                         "exp": int(time.time()) + 300}, other, algorithm="RS256",
                        headers={"kid": "test-key"})
    assert verifier.verify(forged) is None


def test_roles_from_other_clients_are_ignored(signer):
    verifier, sign = signer
    claims = verifier.verify(sign(resource_access={"other-app": {"roles": ["admin"]}}))
    caller = caller_from_claims(claims, "resident-expert-wiki")
    assert not caller.has("reader")
