"""Environment configuration loading for catalog_admin.

Secrets are read from environment variables (optionally via a local .env file)
and never written to disk, logged, or echoed back to the terminal.
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PACKAGE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_OUTPUT_DIR = PACKAGE_DIR / "output"
DEFAULT_RUNS_DIR = PACKAGE_DIR / "runs"

REQUIRED_VARS = (
    "SHOPIFY_STORE_DOMAIN",
    "SHOPIFY_CLIENT_ID",
    "SHOPIFY_CLIENT_SECRET",
)


class ConfigError(Exception):
    """Raised when required configuration is missing or malformed."""


@dataclass(frozen=True)
class Config:
    store_domain: str
    client_id: str
    client_secret: str
    api_version: str

    @property
    def admin_token_url(self) -> str:
        return f"https://{self.store_domain}/admin/oauth/access_token"

    @property
    def graphql_url(self) -> str:
        return f"https://{self.store_domain}/admin/api/{self.api_version}/graphql.json"


def _normalize_domain(raw: str) -> str:
    domain = raw.strip()
    domain = domain.removeprefix("https://").removeprefix("http://")
    domain = domain.rstrip("/")
    return domain


def load_config(env_file: Path | None = None) -> Config:
    """Load configuration from environment variables / a .env file.

    Raises ConfigError listing every missing variable if any are absent, so
    the user gets one clear message instead of an obscure downstream failure.
    """
    dotenv_path = env_file or (PACKAGE_DIR / ".env")
    if dotenv_path.exists():
        load_dotenv(dotenv_path, override=False)

    missing = [name for name in REQUIRED_VARS if not os.environ.get(name)]
    if missing:
        raise ConfigError(
            "Missing required environment variable(s): "
            + ", ".join(missing)
            + f".\nCreate {PACKAGE_DIR / '.env'} from .env.example and fill in real values."
        )

    domain = _normalize_domain(os.environ["SHOPIFY_STORE_DOMAIN"])
    if not domain.endswith(".myshopify.com"):
        raise ConfigError(
            f"SHOPIFY_STORE_DOMAIN ({domain!r}) does not look like a "
            "*.myshopify.com domain. Use the store's myshopify.com domain, "
            "not a custom/storefront domain."
        )

    api_version = os.environ.get("SHOPIFY_API_VERSION", "2026-07").strip()

    return Config(
        store_domain=domain,
        client_id=os.environ["SHOPIFY_CLIENT_ID"].strip(),
        client_secret=os.environ["SHOPIFY_CLIENT_SECRET"].strip(),
        api_version=api_version,
    )
