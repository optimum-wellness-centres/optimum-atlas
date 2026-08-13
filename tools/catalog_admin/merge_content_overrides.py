"""Merges content_overrides.py (SEO/tags/collections/description fixes) into
the regulatory-enrichment CSV, producing the final proposal CSV for this
enrichment pass. Tag overrides are added to each product's EXISTING live
tags (never a blind replace) so diff.py computes a clean add-only delta.
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.models import CSV_COLUMNS, format_collection_titles, format_tags, parse_tags
from content_overrides import OVERRIDES

REGULATORY_CSV = "output/regulatory_enrichment_researched_20260811T173835Z.csv"
EXPORT_CSV = "output/catalog_export_20260811T165120Z.csv"


def main() -> None:
    with open(EXPORT_CSV, newline="", encoding="utf-8") as f:
        live_by_id = {r["shopify_product_id"]: r for r in csv.DictReader(f)}

    with open(REGULATORY_CSV, newline="", encoding="utf-8") as f:
        reg_rows = list(csv.DictReader(f))

    applied = 0
    for row in reg_rows:
        pid = row["shopify_product_id"]
        live = live_by_id.get(pid)
        if live is None:
            continue
        title = live["title"]
        override = OVERRIDES.get(title)
        if override is None:
            continue

        if "seo_title" in override:
            row["seo_title"] = override["seo_title"]
        if "seo_description" in override:
            row["seo_description"] = override["seo_description"]
        if "description_html" in override:
            row["description_html"] = override["description_html"]
        if "collections" in override:
            row["collections"] = format_collection_titles(override["collections"])
        if "add_tags" in override:
            existing = parse_tags(live["tags"])
            merged = existing + [t for t in override["add_tags"] if t not in existing]
            row["tags"] = format_tags(merged)

        applied += 1

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = Path(f"output/catalog_enrichment_proposal_{stamp}.csv")
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(reg_rows)

    print(f"Applied content overrides to {applied} products.")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
