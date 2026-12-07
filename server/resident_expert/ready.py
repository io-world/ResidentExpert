"""Prints one clear message in the terminal once the whole setup can be used.

The wiki server starts in a second or two, but Keycloak takes longer, and its
log lines scroll past for a while. So this waits until both answer, then says so.
"""

from __future__ import annotations

import threading
import time
import urllib.error
import urllib.request
from typing import Callable

from .config import Settings


def _answers(url: str) -> bool:
    """True when anything is listening and replying at this address, even with an error code."""
    try:
        urllib.request.urlopen(url, timeout=3).close()
        return True
    except urllib.error.HTTPError:
        return True
    except Exception:
        return False


def _keys_available(url: str) -> bool:
    """True when Keycloak serves the signing keys, which means the realm is loaded."""
    try:
        with urllib.request.urlopen(url, timeout=3) as response:
            return response.status == 200
    except Exception:
        return False


def banner(settings: Settings) -> str:
    # The admin console is used straight from this machine, never through the
    # HTTPS front, so it is not offered to other machines.
    admin = "http://localhost:8080/admin  (this machine only)"
    lines = [
        f"ResidentExpert is ready. This is {settings.team_name}'s expert.",
        "",
        f"  Web app         {settings.public_url}",
        f"  AI clients      {settings.resource_url}  (connect as {settings.connection_name})",
        f"  Keycloak admin  {admin}",
        "",
        "  Stop with Ctrl+C.",
    ]
    width = max(len(line) for line in lines) + 2
    rule = "=" * width
    return "\n".join(["", rule, *lines, rule, ""])


def announce_when_ready(
    settings: Settings,
    wiki_up: Callable[[], bool] | None = None,
    keycloak_up: Callable[[], bool] | None = None,
    say: Callable[[str], None] | None = None,
    pause: float = 2.0,
    slow_after: float = 120.0,
) -> threading.Thread:
    """Starts a background check and returns straight away."""
    wiki_up = wiki_up or (lambda: _answers(f"http://127.0.0.1:{settings.port}/api/me"))
    keycloak_up = keycloak_up or (lambda: _keys_available(settings.jwks_url))
    say = say or (lambda text: print(text, flush=True))

    def watch() -> None:
        started = time.monotonic()
        warned = False
        while not (wiki_up() and keycloak_up()):
            if not warned and time.monotonic() - started > slow_after:
                warned = True
                say("\nStill waiting for Keycloak. Sign-in will not work until it is up. "
                    "If this goes on, look at its log lines above for an error.\n")
            time.sleep(pause)
        say(banner(settings))

    thread = threading.Thread(target=watch, name="ready-check", daemon=True)
    thread.start()
    return thread
