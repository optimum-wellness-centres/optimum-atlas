"""Centralized Shopify GraphQL Admin API transport.

Every GraphQL request in this project goes through ShopifyClient.execute()
so that auth headers, throttle handling, retries, and error surfacing are
handled in exactly one place.
"""
from __future__ import annotations

import logging
import random
import time
from collections.abc import Iterator
from typing import Any

import httpx

from catalog_admin.auth import TokenManager
from catalog_admin.config import Config

logger = logging.getLogger("catalog_admin.shopify_client")

MAX_ATTEMPTS = 5
BASE_BACKOFF_SECONDS = 1.0
MAX_BACKOFF_SECONDS = 30.0


class ShopifyGraphQLError(Exception):
    """Raised for GraphQL-level errors (top-level "errors" array)."""

    def __init__(self, errors: list[dict[str, Any]]):
        self.errors = errors
        super().__init__("; ".join(e.get("message", str(e)) for e in errors))


class ShopifyHTTPError(Exception):
    """Raised for non-recoverable HTTP-level failures."""


class ShopifyClient:
    def __init__(
        self,
        config: Config,
        token_manager: TokenManager,
        http_client: httpx.Client | None = None,
    ) -> None:
        self._config = config
        self._tokens = token_manager
        self._http = http_client or httpx.Client(timeout=60.0)
        self._owns_http = http_client is None

    def close(self) -> None:
        self._tokens.close()
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> "ShopifyClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def execute(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a GraphQL query/mutation and return its "data" payload.

        Raises ShopifyGraphQLError for top-level GraphQL errors that survive
        retries. Per-mutation `userErrors` are NOT raised here — callers must
        check those explicitly, since they represent valid-but-rejected
        input rather than transport failures.
        """
        last_exc: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                payload = self._post(query, variables or {})
            except (httpx.RequestError, ShopifyHTTPError) as exc:
                last_exc = exc
                if attempt == MAX_ATTEMPTS:
                    raise
                self._sleep_backoff(attempt)
                continue

            errors = payload.get("errors")
            if errors:
                if _is_throttled(errors) and attempt < MAX_ATTEMPTS:
                    self._sleep_for_throttle(errors)
                    continue
                raise ShopifyGraphQLError(errors)

            return payload.get("data", {})

        # Unreachable in practice: the loop always returns or raises.
        raise last_exc or ShopifyHTTPError("Exhausted retries with no response")

    def _post(self, query: str, variables: dict[str, Any]) -> dict[str, Any]:
        token = self._tokens.get_token()
        response = self._http.post(
            self._config.graphql_url,
            json={"query": query, "variables": variables},
            headers={
                "X-Shopify-Access-Token": token,
                "Content-Type": "application/json",
            },
        )
        if response.status_code == 429:
            retry_after = float(response.headers.get("Retry-After", BASE_BACKOFF_SECONDS))
            time.sleep(retry_after)
            raise ShopifyHTTPError("HTTP 429 rate limited")
        if response.status_code >= 500:
            raise ShopifyHTTPError(f"HTTP {response.status_code} from Shopify")
        if response.status_code == 401:
            raise ShopifyHTTPError(
                "HTTP 401 Unauthorized — access token was rejected. Check "
                "SHOPIFY_CLIENT_ID/SHOPIFY_CLIENT_SECRET and that the app "
                "is installed on this store."
            )
        if response.status_code >= 400:
            raise ShopifyHTTPError(f"HTTP {response.status_code}: {response.text[:500]}")
        return response.json()

    def _sleep_backoff(self, attempt: int) -> None:
        delay = min(BASE_BACKOFF_SECONDS * (2 ** (attempt - 1)), MAX_BACKOFF_SECONDS)
        delay += random.uniform(0, delay * 0.25)
        time.sleep(delay)

    def _sleep_for_throttle(self, errors: list[dict[str, Any]]) -> None:
        wait_seconds = BASE_BACKOFF_SECONDS
        for error in errors:
            status = (
                error.get("extensions", {})
                .get("cost", {})
                .get("throttleStatus")
            )
            requested = error.get("extensions", {}).get("cost", {}).get("requestedQueryCost")
            if status and requested:
                available = status.get("currentlyAvailable", 0)
                restore_rate = status.get("restoreRate", 1) or 1
                needed = max(requested - available, 0)
                wait_seconds = max(wait_seconds, needed / restore_rate)
        logger.debug("Throttled by Shopify; sleeping %.2fs", wait_seconds)
        time.sleep(wait_seconds)

    def paginate(
        self,
        query: str,
        variables: dict[str, Any],
        connection_path: tuple[str, ...],
        *,
        cursor_var: str = "after",
    ) -> Iterator[dict[str, Any]]:
        """Yield every node from a top-level cursor-paginated connection.

        `connection_path` locates the Connection object within the response
        data, e.g. ("products",) for {products {edges {node} pageInfo}}.
        """
        cursor: str | None = variables.get(cursor_var)
        while True:
            page_vars = {**variables, cursor_var: cursor}
            data = self.execute(query, page_vars)
            connection: Any = data
            for key in connection_path:
                connection = connection[key]
            for edge in connection["edges"]:
                yield edge["node"]
            page_info = connection["pageInfo"]
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")


def _is_throttled(errors: list[dict[str, Any]]) -> bool:
    return any(e.get("extensions", {}).get("code") == "THROTTLED" for e in errors)
