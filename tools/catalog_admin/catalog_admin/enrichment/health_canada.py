"""Health Canada Licensed Natural Health Products Database client — NOT YET IMPLEMENTED.

This module defines the interface regulatory_matcher.py and the future
`enrich regulatory` command are built against, so that plugging in a real
client later doesn't require touching matching/CLI logic.

Deliberately not built yet: as of this version we have not confirmed the
current official access method (public API vs. bulk data export vs. site
search) for Health Canada's Licensed Natural Health Products Database. That
should be verified against Health Canada's current documentation — the
same way Shopify's API details were verified in this project rather than
assumed — before writing a live client.
"""
from __future__ import annotations

from typing import Protocol

from catalog_admin.enrichment.models import RegulatoryRecord


class HealthCanadaClient(Protocol):
    """What a real Health Canada client must implement."""

    def lookup_by_npn(self, npn: str) -> RegulatoryRecord | None:
        """Fetch the record for an exact, already-known NPN."""
        ...

    def search(self, product_name: str, licence_holder: str | None = None) -> list[RegulatoryRecord]:
        """Search by product name (optionally narrowed by brand/licence holder).

        Returns every plausible candidate — matching confidently is
        regulatory_matcher.py's job, not the client's.
        """
        ...


class NotImplementedHealthCanadaClient:
    """Placeholder client so callers fail loudly and clearly, not silently."""

    def lookup_by_npn(self, npn: str) -> RegulatoryRecord | None:
        raise NotImplementedError(
            "Health Canada API integration is not implemented yet. See "
            "catalog_admin/enrichment/health_canada.py."
        )

    def search(self, product_name: str, licence_holder: str | None = None) -> list[RegulatoryRecord]:
        raise NotImplementedError(
            "Health Canada API integration is not implemented yet. See "
            "catalog_admin/enrichment/health_canada.py."
        )
