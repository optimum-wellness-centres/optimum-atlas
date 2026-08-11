from __future__ import annotations

import dataclasses

from catalog_admin.models import CollectionMembership
from catalog_admin.enrichment.models import RegulatoryRecord
from catalog_admin.enrichment.pipeline import (
    SKIPPED_PROTECTED,
    enrich_catalog,
    enrich_product,
    summarize_outcomes,
)
from catalog_admin.enrichment.regulatory_matcher import NEEDS_REVIEW, NOT_APPLICABLE, VERIFIED


class _FakeHCClient:
    def __init__(self, records: dict[str, RegulatoryRecord]) -> None:
        self._records = records

    def lookup_by_npn(self, npn: str) -> RegulatoryRecord | None:
        return self._records.get(npn)


def _record(npn="80123456"):
    return RegulatoryRecord(
        npn=npn, product_name="Magnesium Bisglycinate", licence_holder="Metagenics",
        medicinal_ingredients="Magnesium (bisglycinate) - 100 mg",
        non_medicinal_ingredients="Cellulose, Water",
        recommended_use="Helps support normal muscle function.",
        recommended_dose="Adults: 2 capsule daily",
        cautions_warnings="Cautions and Warnings: Consult a health care practitioner.",
        source_url="https://health-products.canada.ca/lnhpd-bdpsnh/info?licence=80123456",
        retrieved_at="2026-08-11T12:00:00+00:00",
    )


def test_non_supplement_is_marked_not_applicable(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Personal Care > LED Light Therapy Devices",
        product_type="Red Light Therapy Panel",
        tags=["red light"],
        metafields={},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == NOT_APPLICABLE
    assert row["compliance.regulatory_status"] == NOT_APPLICABLE
    assert row["supplement.npn"] == ""  # never touched


def test_supplement_with_no_npn_needs_review(live_product):
    product = dataclasses.replace(
        live_product, category="Health & Beauty > Vitamins & Supplements", metafields={}
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == NEEDS_REVIEW
    assert outcome.npn_used is None
    assert "no product-name/brand search" in row["compliance.verification_notes"].lower() or \
        "no product-name/brand search" in outcome.note.lower()


def test_supplement_with_existing_npn_gets_verified(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
    )
    row, outcome = enrich_product(product, _FakeHCClient({"80123456": _record()}))
    assert outcome.status == VERIFIED
    assert row["supplement.npn"] == "80123456"
    assert "Magnesium" in row["supplement.medicinal_ingredients"]
    assert row["compliance.regulatory_status"] == VERIFIED
    assert row["compliance.regulatory_source"].startswith("https://health-products.canada.ca")


def test_npn_extracted_from_description_when_metafield_empty(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        description_html="<p>Health Canada NPN: 80123456. Great product.</p>",
        metafields={"supplement.npn": ""},
    )
    row, outcome = enrich_product(product, _FakeHCClient({"80123456": _record()}))
    assert outcome.status == VERIFIED
    assert outcome.npn_used == "80123456"


def test_npn_not_found_in_hc_database_needs_review(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))  # HC has no record for this NPN
    assert outcome.status == NEEDS_REVIEW
    assert "not been found" in outcome.note.lower() or "no matching licence" in outcome.note.lower()


def test_enrichment_never_touches_unrelated_columns(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
    )
    row, _ = enrich_product(product, _FakeHCClient({"80123456": _record()}))
    for untouched in ("title", "tags", "collections", "seo_title", "seo_description",
                       "product_type", "description_html", "supplement.allergen_information",
                       "supplement.testing_certifications", "supplement.serving_size"):
        assert row[untouched] == "", f"{untouched} should be blank (unchanged)"


def test_protected_collection_product_is_skipped_entirely(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
        collections=[
            CollectionMembership(
                id="gid://shopify/Collection/500", title="MVA & WCB Packages", is_manual=True
            )
        ],
    )
    row, outcome = enrich_product(product, _FakeHCClient({"80123456": _record()}))
    assert outcome.status == SKIPPED_PROTECTED
    # Every editable column must be blank — not even "Not applicable".
    assert row["compliance.regulatory_status"] == ""
    assert row["supplement.npn"] == ""


def test_enrich_catalog_and_summarize(live_product):
    supplement = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
    )
    equipment = dataclasses.replace(
        live_product,
        product_id="gid://shopify/Product/2002",
        category="LED Light Therapy Devices",
        product_type="Red Light Panel",
        tags=[],
        metafields={},
    )
    rows, outcomes = enrich_catalog([supplement, equipment], _FakeHCClient({"80123456": _record()}))
    assert len(rows) == 2
    counts = summarize_outcomes(outcomes)
    assert counts[VERIFIED] == 1
    assert counts[NOT_APPLICABLE] == 1
