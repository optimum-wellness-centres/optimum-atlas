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

from catalog_admin.local_settings import supplier_rule
from catalog_admin.enrichment.curated import (
    AMBIGUOUS_NOTES,
    ELECTROLYTE_RECLASSIFICATION_NOTE,
    SUPPLIER_NOTE,
    curated_npn_for,
    curated_status_for,
)
from catalog_admin.enrichment.health_canada import HealthCanadaAPIError, LNHPDClient
from catalog_admin.enrichment.regulatory_matcher import (
    NEEDS_REVIEW,
    NOT_APPLICABLE,
    SUPPLIER_DATA_ONLY,
    VERIFIED,
    extract_npn_from_text,
    is_likely_supplement,
)
from catalog_admin.content_quality import is_predominantly_french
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


def _find_npn(product: ProductRecord) -> tuple[str | None, str | None]:
    existing = product.metafields.get("supplement.npn", "").strip()
    if existing:
        return existing, "existing metafield"
    description_npn = extract_npn_from_text(product.description_text)
    if description_npn:
        return description_npn, "product description"
    curated_npn = curated_npn_for(product)
    if curated_npn:
        return curated_npn, "curated manufacturer/supplier research"
    return None, None


_UNORDERED_MULTILINE_FIELDS = {
    "supplement.medicinal_ingredients",
    "supplement.recommended_use",
    "supplement.recommended_dose",
    "supplement.cautions_warnings",
}


def _equivalent_regulatory_value(key: str, left: str, right: str) -> bool:
    if key == "supplement.non_medicinal_ingredients":
        normalize = lambda value: sorted(p.strip() for p in value.split(",") if p.strip())
        return normalize(left) == normalize(right)
    if key in _UNORDERED_MULTILINE_FIELDS:
        normalize = lambda value: sorted(line.strip() for line in value.splitlines() if line.strip())
        return normalize(left) == normalize(right)
    return left == right


def _propose_if_changed(
    row: dict[str, str], product: ProductRecord, key: str, value: str
) -> None:
    current = product.metafields.get(key, "")
    if not _equivalent_regulatory_value(key, current, value):
        row[key] = value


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

    curated_status = curated_status_for(product)
    if curated_status is not None:
        _propose_if_changed(
            row,
            product,
            "compliance.regulatory_status",
            curated_status.status,
        )
        _propose_if_changed(
            row,
            product,
            "compliance.verification_notes",
            curated_status.note,
        )
        return row, EnrichmentOutcome(
            product.product_id,
            product.title,
            curated_status.status,
            None,
            curated_status.note,
        )

    # A human-verified exact-title/vendor NPN is stronger evidence than the
    # broad category/type/tag heuristic. This matters for licensed topical
    # NHPs, which Shopify may classify as personal care rather than as a
    # supplement.
    if not is_likely_supplement(product) and curated_npn_for(product) is None:
        row["compliance.regulatory_status"] = NOT_APPLICABLE
        return row, EnrichmentOutcome(
            product.product_id, product.title, NOT_APPLICABLE, None,
            "Not classified as a supplement/NHP — regulatory enrichment skipped.",
        )

    if supplier_rule(product.title, product.vendor):
        row["compliance.regulatory_status"] = SUPPLIER_DATA_ONLY
        if product.metafields.get("compliance.regulatory_status") != SUPPLIER_DATA_ONLY:
            row["compliance.verification_notes"] = SUPPLIER_NOTE
        return row, EnrichmentOutcome(
            product.product_id, product.title, SUPPLIER_DATA_ONLY, None, SUPPLIER_NOTE
        )

    if product.title.startswith("Insaltd"):
        row["compliance.regulatory_status"] = NOT_APPLICABLE
        if product.metafields.get("compliance.regulatory_status") != NOT_APPLICABLE:
            row["compliance.verification_notes"] = ELECTROLYTE_RECLASSIFICATION_NOTE
        return row, EnrichmentOutcome(
            product.product_id,
            product.title,
            NOT_APPLICABLE,
            None,
            ELECTROLYTE_RECLASSIFICATION_NOTE,
        )

    npn, npn_basis = _find_npn(product)
    if not npn:
        note = AMBIGUOUS_NOTES.get(product.title) or (
            "No NPN found in existing metafields or description text. Health "
            "Canada's public API has no product-name/brand search — resolving "
            "this needs a manual NPN lookup (or a future bulk-extract-based "
            "name-matching pipeline, deliberately not built here to avoid a "
            "false match)."
        )
        row["compliance.regulatory_status"] = NEEDS_REVIEW
        if product.metafields.get("compliance.regulatory_status") != NEEDS_REVIEW:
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

    # LNHPD returns text in the language the licence holder filed in, even
    # with lang=en; several Quebec licensees filed French-only. Never propose
    # French storefront text -- keep the live value and flag for translation.
    french_fields = [
        key
        for key, value in (
            ("supplement.non_medicinal_ingredients", record.non_medicinal_ingredients),
            ("supplement.recommended_use", record.recommended_use),
            ("supplement.recommended_dose", record.recommended_dose),
            ("supplement.cautions_warnings", record.cautions_warnings),
        )
        if is_predominantly_french(value)
    ]

    for key, value in (
        ("supplement.npn", record.npn),
        ("supplement.medicinal_ingredients", record.medicinal_ingredients),
        ("supplement.non_medicinal_ingredients", record.non_medicinal_ingredients),
        ("supplement.recommended_use", record.recommended_use),
        ("supplement.recommended_dose", record.recommended_dose),
        ("supplement.cautions_warnings", record.cautions_warnings),
        ("compliance.regulatory_status", VERIFIED),
        ("compliance.regulatory_source", record.source_url),
        ("compliance.last_verified", record.retrieved_at[:10]),
    ):
        if key in french_fields:
            continue
        _propose_if_changed(row, product, key, value)
    if (
        product.metafields.get("supplement.npn", "").strip() == record.npn
        and product.metafields.get("compliance.regulatory_status", "").strip() == VERIFIED
    ):
        # Preserve the stronger human-authored audit trail on products that
        # are already verified. Blank means unchanged in a proposal CSV.
        note = product.metafields.get("compliance.verification_notes", "")
    else:
        note = (
            f"Verified via exact NPN {record.npn} match against Health Canada "
            f"LNHPD using {npn_basis} (licence product name: "
            f"{record.product_name!r}, licence holder: {record.licence_holder!r})."
        )
        if record.product_name.strip().lower() != product.title.strip().lower():
            note += (
                " The registered and Shopify product names differ; the "
                "NPN/formulation was manually cross-checked."
            )
        row["compliance.verification_notes"] = note
    if french_fields:
        note += (
            f" LNHPD returned French text for {', '.join(french_fields)}; not proposed. "
            "Needs an English translation before it can be written."
        )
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
