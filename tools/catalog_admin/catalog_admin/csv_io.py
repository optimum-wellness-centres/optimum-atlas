"""CSV reading shared by diff/apply, plus fetching live state for a CSV's rows."""
from __future__ import annotations

import csv
from pathlib import Path

from catalog_admin.models import ProductRecord
from catalog_admin.products import fetch_product_by_id
from catalog_admin.shopify_client import ShopifyClient

PRODUCT_GID_PREFIX = "gid://shopify/Product/"


def read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def fetch_live_products_for_rows(
    client: ShopifyClient, rows: list[dict[str, str]]
) -> dict[str, ProductRecord]:
    """Fetch current live state for every distinct, well-formed product ID in rows.

    IDs that are missing/malformed are simply skipped here — validators.py
    reports those as errors; this function only needs to resolve the ones
    worth checking against Shopify.
    """
    ids = {
        row.get("shopify_product_id", "").strip()
        for row in rows
        if row.get("shopify_product_id", "").strip().startswith(PRODUCT_GID_PREFIX)
    }
    live: dict[str, ProductRecord] = {}
    for product_id in sorted(ids):
        record = fetch_product_by_id(client, product_id)
        if record is not None:
            live[product_id] = record
    return live
