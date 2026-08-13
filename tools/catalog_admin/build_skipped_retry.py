"""Extract the two Collective rows skipped by the guarded 2026-08-12 apply."""
from __future__ import annotations

import csv
from pathlib import Path

from catalog_admin.models import CSV_COLUMNS
from catalog_admin.local_settings import shopify_id


SOURCE = Path("output/xymogen_eversio_update_20260812.csv")
DESTINATION = Path("output/xymogen_eversio_retry_20260812.csv")
SKIPPED_IDS = {
    shopify_id("Product", "skipped_retry_product_01"),  # XymoZyme
    shopify_id("Product", "skipped_retry_product_02"),  # Iron Glycinate
}

with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
    rows = [
        row
        for row in csv.DictReader(source_file)
        if row["shopify_product_id"] in SKIPPED_IDS
    ]

assert {row["shopify_product_id"] for row in rows} == SKIPPED_IDS

with DESTINATION.open("w", newline="", encoding="utf-8") as destination_file:
    writer = csv.DictWriter(destination_file, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(rows)

print(f"Wrote {len(rows)} rows to {DESTINATION}")
