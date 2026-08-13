from __future__ import annotations

import dataclasses

from catalog_admin.enrichment.models import RegulatoryRecord
from catalog_admin.enrichment.regulatory_matcher import (
    NEEDS_REVIEW,
    SUPPLIER_DATA_ONLY,
    VERIFIED,
    extract_npn_from_text,
    is_likely_supplement,
    match_product,
)


def _record(npn="80123456", name="Magnesium Bisglycinate", holder="Metagenics"):
    return RegulatoryRecord(
        npn=npn, product_name=name, licence_holder=holder,
        medicinal_ingredients="Magnesium 100mg", non_medicinal_ingredients="",
        recommended_use="Supports muscle function", recommended_dose="1 capsule daily",
        cautions_warnings="", source_url="https://health-products.canada.ca/x",
        retrieved_at="2026-08-11",
    )


def test_exact_npn_match_is_verified(live_product):
    live_product.metafields["supplement.npn"] = "80123456"
    result = match_product(live_product, [_record()])
    assert result.status == VERIFIED
    assert result.matched_record is not None


def test_no_candidates_is_supplier_data_only(live_product):
    result = match_product(live_product, [])
    assert result.status == SUPPLIER_DATA_ONLY
    assert result.matched_record is None


def test_name_similarity_alone_is_never_verified(live_product):
    live_product.metafields["supplement.npn"] = ""
    result = match_product(live_product, [_record(name=live_product.title, holder=live_product.vendor)])
    assert result.status != VERIFIED
    assert result.matched_record is None


def test_conflicting_npn_across_candidates_needs_review(live_product):
    live_product.metafields["supplement.npn"] = "80123456"
    record_a = _record(npn="80123456", name="Product A")
    record_b = _record(npn="80123456", name="Product B")
    result = match_product(live_product, [record_a, record_b])
    assert result.status == NEEDS_REVIEW
    assert result.matched_record is None


def test_extract_npn_from_text_finds_labelled_npn():
    assert extract_npn_from_text("Health Canada NPN: 80123456 approved") == "80123456"
    assert extract_npn_from_text("no npn mentioned here") is None


def test_is_likely_supplement_true_when_npn_already_set(live_product):
    live_product.metafields["supplement.npn"] = "80123456"
    assert is_likely_supplement(live_product) is True


def test_is_likely_supplement_true_for_supplement_category(live_product):
    product = dataclasses.replace(live_product, category="Health & Beauty > Vitamins & Supplements")
    assert is_likely_supplement(product) is True


def test_is_likely_supplement_true_for_pre_workout_product_type(live_product):
    product = dataclasses.replace(
        live_product,
        category="",
        product_type="Stimulant Pre-Workout",
        tags=["sports-nutrition", "pre-workout"],
        metafields={},
    )
    assert is_likely_supplement(product) is True


def test_is_likely_supplement_false_for_equipment(live_product):
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Personal Care > LED Light Therapy Devices",
        product_type="Red Light Therapy Panel",
        tags=["red light", "recovery"],
        metafields={},
    )
    assert is_likely_supplement(product) is False
