"""Regulatory enrichment pipeline: scans the catalogue and produces a
proposal CSV — it never writes to Shopify itself. The output CSV is in the
exact same shape as `export`'s, so it flows through the existing
diff/apply/backup/rollback pipeline like any LLM-edited CSV, getting the
same validation and review-before-write guarantees.

Only supplement.npn/medicinal_ingredients/non_medicinal_ingredients/
recommended_use/recommended_dose/cautions_warnings and the four
compliance.* fields are ever populated here — everything else in the
output row is blank ("leave unchanged"). Health Canada does not provide
allergen information, testing/certification claims, serving size, or
servings-per-container, so this pipeline never touches those columns
(never inferring or inventing them elsewhere in the app either).
"""
from __future__ import annotations

import time
from dataclasses import dataclass

from catalog_admin.enrichment.health_canada import HealthCanadaAPIError, LNHPDClient
from catalog_admin.enrichment.regulatory_matcher import (
    NEEDS_REVIEW,
    NOT_APPLICABLE,
    VERIFIED,
    extract_npn_from_text,
    is_likely_supplement,
)
from catalog_admin.models import CSV_COLUMNS, ProductRecord
from catalog_admin.protected import protected_collection_membership

# Be a polite, low-volume client of a free government API with no stated
# rate limit rather than assuming unlimited throughput is fine.
REQUEST_PACING_SECONDS = 0.3

# Not a real compliance.regulatory_status value — an internal outcome label
# for products this pipeline deliberately never touches at all (validators.py
# would reject any write to them anyway; skipping here means their CSV row
# stays fully blank instead of tripping that rejection).
SKIPPED_PROTECTED = "skipped (protected product)"


@dataclass
class EnrichmentOutcome:
    product_id: str
    title: str
    status: str
    npn_used: str | None
    note: str


def _find_existing_npn(product: ProductRecord) -> str | None:
    existing = product.metafields.get("supplement.npn", "").strip()
    if existing:
        return existing
    return extract_npn_from_text(product.description_text)


def enrich_product(
    product: ProductRecord, hc_client: LNHPDClient
) -> tuple[dict[str, str], EnrichmentOutcome]:
    """Returns (csv_row, outcome). csv_row always has the full CSV_COLUMNS
    keys (blank = unchanged) so it can be written straight into an
    enrichment CSV alongside every other product's row.
    """
    row = {col: "" for col in CSV_COLUMNS}
    row["shopify_product_id"] = product.product_id
    row["shopify_updated_at"] = product.updated_at
    row["editable_fields_hash"] = product.to_csv_row()["editable_fields_hash"]

    protected_collection = protected_collection_membership(product)
    if protected_collection is not None:
        # Leave the row fully blank — no proposed change at all, not even
        # "Not applicable" — this product is entirely out of scope.
        return row, EnrichmentOutcome(
            product.product_id, product.title, SKIPPED_PROTECTED, None,
            f"In protected collection {protected_collection!r}; not analyzed.",
        )

    if not is_likely_supplement(product):
        row["compliance.regulatory_status"] = NOT_APPLICABLE
        return row, EnrichmentOutcome(
            product.product_id, product.title, NOT_APPLICABLE, None,
            "Not classified as a supplement/NHP — regulatory enrichment skipped.",
        )

    npn = _find_existing_npn(product)
    if not npn:
        note = (
            "No NPN found in existing metafields or description text. Health "
            "Canada's public API has no product-name/brand search — resolving "
            "this needs a manual NPN lookup (or a future bulk-extract-based "
            "name-matching pipeline, deliberately not built here to avoid a "
            "false match)."
        )
        row["compliance.regulatory_status"] = NEEDS_REVIEW
        row["compliance.verification_notes"] = note
        return row, EnrichmentOutcome(product.product_id, product.title, NEEDS_REVIEW, None, note)

    try:
        record = hc_client.lookup_by_npn(npn)
    except HealthCanadaAPIError as exc:
        note = f"Health Canada API error while looking up NPN {npn}: {exc}"
        row["compliance.regulatory_status"] = NEEDS_REVIEW
        row["compliance.verification_notes"] = note
        return row, EnrichmentOutcome(product.product_id, product.title, NEEDS_REVIEW, npn, note)

    if record is None:
        note = (
            f"NPN {npn} found in product data but no matching licence exists in "
            "Health Canada's database — may be delisted, mistyped, or a "
            "data-entry error. Verify manually."
        )
        row["compliance.regulatory_status"] = NEEDS_REVIEW
        row["compliance.verification_notes"] = note
        return row, EnrichmentOutcome(product.product_id, product.title, NEEDS_REVIEW, npn, note)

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
        f"(licence product name: {record.product_name!r}, licence holder: "
        f"{record.licence_holder!r} — compare against this product's own "
        "title/vendor before trusting the match)."
    )
    row["compliance.verification_notes"] = note
    return row, EnrichmentOutcome(product.product_id, product.title, VERIFIED, npn, note)


def enrich_catalog(
    products: list[ProductRecord], hc_client: LNHPDClient
) -> tuple[list[dict[str, str]], list[EnrichmentOutcome]]:
    rows: list[dict[str, str]] = []
    outcomes: list[EnrichmentOutcome] = []
    for i, product in enumerate(products):
        row, outcome = enrich_product(product, hc_client)
        rows.append(row)
        outcomes.append(outcome)
        if outcome.npn_used and i < len(products) - 1:
            time.sleep(REQUEST_PACING_SECONDS)
    return rows, outcomes


def summarize_outcomes(outcomes: list[EnrichmentOutcome]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for outcome in outcomes:
        counts[outcome.status] = counts.get(outcome.status, 0) + 1
    return counts
