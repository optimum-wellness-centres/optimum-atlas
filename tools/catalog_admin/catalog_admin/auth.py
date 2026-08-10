"""Shopify client-credentials authentication.

Implements Shopify's documented client-credentials grant for trusted,
server-to-server integrations owned by the same organization that owns the
store: https://shopify.dev/docs/apps/build/authentication-authorization/access-tokens/client-credentials-grant

Access tokens are requested on demand and cached in memory for the lifetime
of the process. Tokens are never written to disk. The caller never needs to
generate or paste a token manually; a new one is requested automatically
whenever the cached token is missing or close to expiry.
"""
from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from catalog_admin.config import Config

# Refresh this many seconds before the token's reported expiry to avoid a
# request failing mid-flight due to a token that expires a moment too soon.
EXPIRY_SAFETY_MARGIN_SECONDS = 60


class AuthError(Exception):
    """Raised when Shopify rejects or cannot fulfil a token request."""


@dataclass
class _CachedToken:
    access_token: str
    scope: str
    expires_at: float  # monotonic clock timestamp


class TokenManager:
    """Fetches and caches an Admin API access token via client-credentials grant."""

    def __init__(self, config: Config, http_client: httpx.Client | None = None) -> None:
        self._config = config
        self._http = http_client or httpx.Client(timeout=30.0)
        self._owns_http = http_client is None
        self._cached: _CachedToken | None = None

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def get_token(self) -> str:
        if self._cached is not None and self._cached.expires_at > time.monotonic():
            return self._cached.access_token
        return self._request_new_token()

    @property
    def granted_scope(self) -> str | None:
        """The scope string returned with the most recently issued token, if any."""
        return self._cached.scope if self._cached else None

    def _request_new_token(self) -> str:
        try:
            response = self._http.post(
                self._config.admin_token_url,
                data={
                    "client_id": self._config.client_id,
                    "client_secret": self._config.client_secret,
                    "grant_type": "client_credentials",
                },
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
        except httpx.RequestError as exc:
            raise AuthError(f"Network error requesting access token: {exc}") from exc

        if response.status_code != 200:
            # Body may contain useful detail (e.g. invalid_client) but never
            # contains the secret we sent, so it's safe to include.
            raise AuthError(
                f"Shopify rejected the client-credentials token request "
                f"(HTTP {response.status_code}): {response.text[:500]}"
            )

        payload = response.json()
        access_token = payload.get("access_token")
        expires_in = payload.get("expires_in")
        scope = payload.get("scope", "")
        if not access_token or not isinstance(expires_in, (int, float)):
            raise AuthError(
                "Unexpected token response shape from Shopify (missing "
                "access_token/expires_in)."
            )

        self._cached = _CachedToken(
            access_token=access_token,
            scope=scope,
            expires_at=time.monotonic() + expires_in - EXPIRY_SAFETY_MARGIN_SECONDS,
        )
        return access_token
