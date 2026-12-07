"""Settings read from environment variables.

Every value has a default that works with the Docker Compose file in this
project, so the alpha runs without extra configuration.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field


def _env(name: str, default: str) -> str:
    return os.environ.get(name, default)


@dataclass
class Settings:
    # Where the wiki's git repository and the SQLite state store live.
    data_dir: str = field(default_factory=lambda: _env("RESIDENTEXPERT_DATA_DIR", "/data"))

    # Address AI clients use to reach this server. Tokens must be issued for it.
    resource_url: str = field(
        default_factory=lambda: _env("RESIDENTEXPERT_RESOURCE_URL", "http://localhost:8000/mcp")
    )

    # Keycloak. The issuer is the address a person's browser sees. The JWKS
    # address is how this server reaches Keycloak, which differs inside Docker.
    issuer_url: str = field(
        default_factory=lambda: _env(
            "RESIDENTEXPERT_ISSUER_URL", "http://localhost:8080/realms/residentexpert"
        )
    )
    jwks_url: str = field(
        default_factory=lambda: _env(
            "RESIDENTEXPERT_JWKS_URL",
            "http://keycloak:8080/realms/residentexpert/protocol/openid-connect/certs",
        )
    )
    # The team this expert belongs to. People and AI clients address it by this name
    # ("ask Support"), which keeps it apart from anyone's personal notes.
    team_name: str = field(default_factory=lambda: _env("RESIDENTEXPERT_TEAM_NAME", "Support").strip() or "Support")

    # The web pages. The public address is what a person types into a browser.
    public_url: str = field(
        default_factory=lambda: _env("RESIDENTEXPERT_PUBLIC_URL", "http://localhost:8000")
    )
    web_client: str = field(
        default_factory=lambda: _env("RESIDENTEXPERT_WEB_CLIENT", "resident-expert-web")
    )

    # Where the built React app lives (frontend/dist, copied into the image).
    web_dist_dir: str = field(
        default_factory=lambda: _env(
            "RESIDENTEXPERT_WEB_DIST",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)))), "frontend", "dist"),
        )
    )

    # The Keycloak client that carries this wiki's roles.
    roles_client: str = field(
        default_factory=lambda: _env("RESIDENTEXPERT_ROLES_CLIENT", "resident-expert-wiki")
    )

    # The model used for ingest and rating. "stub" needs no API key and files
    # each source as a single page, which is enough to try the governed loop.
    model_provider: str = field(default_factory=lambda: _env("RESIDENTEXPERT_MODEL_PROVIDER", "stub"))
    model_name: str = field(default_factory=lambda: _env("RESIDENTEXPERT_MODEL_NAME", "claude-sonnet-5-5"))
    model_base_url: str = field(default_factory=lambda: _env("RESIDENTEXPERT_MODEL_BASE_URL", ""))
    model_api_key: str = field(default_factory=lambda: _env("ANTHROPIC_API_KEY", ""))

    # A sample pack to fill an empty expert from, by folder name under samples/.
    # Empty means a blank expert. Set by "./start.sh sample".
    sample: str = field(default_factory=lambda: _env("RESIDENTEXPERT_SAMPLE", "").strip())
    samples_dir: str = field(
        default_factory=lambda: _env(
            "RESIDENTEXPERT_SAMPLES_DIR",
            os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(
                os.path.abspath(__file__)))), "samples"),
        )
    )

    host: str = field(default_factory=lambda: _env("RESIDENTEXPERT_HOST", "0.0.0.0"))
    port: int = field(default_factory=lambda: int(_env("RESIDENTEXPERT_PORT", "8000")))

    @property
    def connection_name(self) -> str:
        """The name an AI client lists this expert under, for example support-expert."""
        slug = "".join(c if c.isalnum() else "-" for c in self.team_name.lower()).strip("-")
        return f"{slug or 'team'}-expert"

    @property
    def internal_issuer_url(self) -> str:
        """Keycloak's realm address as this server reaches it."""
        return self.jwks_url.split("/protocol/openid-connect/")[0]

    @property
    def sample_dir(self) -> str:
        """The folder of the sample pack to load, or "" for a blank expert."""
        if not self.sample or "/" in self.sample or self.sample.startswith("."):
            return ""
        return os.path.join(self.samples_dir, self.sample)

    @property
    def wiki_dir(self) -> str:
        return os.path.join(self.data_dir, "wiki-repo")

    @property
    def db_path(self) -> str:
        return os.path.join(self.data_dir, "state.sqlite3")
