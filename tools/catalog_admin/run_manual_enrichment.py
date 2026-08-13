"""One-time script: runs the baseline automated regulatory pipeline, then
overlays manually-researched NPN matches (manual_npn_research.py) for
products the automated pass correctly couldn't resolve on its own (no
name-search API). Writes the merged proposal CSV.
"""
from __future__ import annotations

import csv
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.local_settings import supplier_rule
from catalog_admin.config import DEFAULT_OUTPUT_DIR, load_config
from catalog_admin.enrichment.health_canada import LNHPDClient
from catalog_admin.enrichment.pipeline import enrich_catalog
from catalog_admin.enrichment.regulatory_matcher import NEEDS_REVIEW, VERIFIED, SUPPLIER_DATA_ONLY, NOT_APPLICABLE
from catalog_admin.models import CSV_COLUMNS
from catalog_admin.products import fetch_all_products
from catalog_admin.shopify_client import ShopifyClient
from manual_npn_research import RESEARCHED_NPNS, AMBIGUOUS_NOTES

INSALTD_PREFIX = "Insaltd"
ELECTROLYTE_RECLASSIFICATION_NOTE = (
    "Health Canada issued a public notice reclassifying sports electrolyte "
    "products from the Natural Health Product framework to the food "
    "regulatory framework. No NPN found; likely food-classified rather "
    "than NHP-licensed."
)
SUPPLIER_NOTE = (
    "Existing supplier information is preserved. The product is not Health-Canada-verified."
)


def main() -> None:
    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    products = list(fetch_all_products(client))
    client.close()

    products_by_title = {p.title: p for p in products}

    with LNHPDClient() as hc_client:
        rows, outcomes = enrich_catalog(products, hc_client)

        upgraded = 0
        for row, outcome in zip(rows, outcomes):
            if outcome.status != NEEDS_REVIEW:
                continue
            title = outcome.title

            if title in RESEARCHED_NPNS:
                npn = RESEARCHED_NPNS[title]
                record = hc_client.lookup_by_npn(npn)
                if record is None:
                    continue
                row["supplement.npn"] = record.npn
                row["supplement.medicinal_ingredients"] = record.medicinal_ingredients
                row["supplement.non_medicinal_ingredients"] = record.non_medicinal_ingredients
                row["supplement.recommended_use"] = record.recommended_use
                row["supplement.recommended_dose"] = record.recommended_dose
                row["supplement.cautions_warnings"] = record.cautions_warnings
                row["compliance.regulatory_status"] = VERIFIED
                row["compliance.regulatory_source"] = record.source_url
                row["compliance.last_verified"] = record.retrieved_at[:10]
                note = (
                    f"Verified via exact NPN match against Health Canada LNHPD "
                    f"(manually researched from manufacturer's official site; "
                    f"licence product name: {record.product_name!r}, licence "
                    f"holder: {record.licence_holder!r})."
                )
                if record.product_name.strip().lower() != title.strip().lower():
                    note += (
                        f" Note: Health Canada's registered product name differs "
                        f"from the current marketing name ({title!r}) — likely a "
                        f"manufacturer rename with the licence retained; verify "
                        f"OMMC's specific product against this NPN before trusting."
                    )
                row["compliance.verification_notes"] = note
                upgraded += 1
                continue

            product = products_by_title.get(title)
            is_insaltd = title.startswith(INSALTD_PREFIX)

            if supplier_rule(title, product.vendor if product else ""):
                row["compliance.regulatory_status"] = SUPPLIER_DATA_ONLY
                row["compliance.verification_notes"] = SUPPLIER_NOTE
            elif is_insaltd:
                row["compliance.regulatory_status"] = NOT_APPLICABLE
                row["compliance.verification_notes"] = ELECTROLYTE_RECLASSIFICATION_NOTE
            elif title in AMBIGUOUS_NOTES:
                row["compliance.verification_notes"] = AMBIGUOUS_NOTES[title]

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    output = DEFAULT_OUTPUT_DIR / f"regulatory_enrichment_researched_{stamp}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    print(f"Upgraded {upgraded} products to Verified via manual research.")
    print(f"Wrote {output}")


if __name__ == "__main__":
    main()
