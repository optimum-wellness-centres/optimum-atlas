from __future__ import annotations

import csv
import dataclasses
import io

from catalog_admin.models import (
    CSV_COLUMNS,
    CLEAR_SENTINEL,
    EDITABLE_COLUMNS,
    READONLY_COLUMNS,
    VariantRef,
    compute_editable_hash,
    is_clear_sentinel,
    parse_collection_titles,
    parse_tags,
)


def test_csv_columns_partition_cleanly():
    assert set(EDITABLE_COLUMNS) | set(READONLY_COLUMNS) == set(CSV_COLUMNS)
    assert set(EDITABLE_COLUMNS) & set(READONLY_COLUMNS) == set()


def test_protected_fields_never_editable():
    for protected in ("shopify_product_id", "handle", "vendor", "status", "sku_reference",
                       "barcode_reference", "variant_reference", "shopify_updated_at"):
        assert protected in READONLY_COLUMNS
        assert protected not in EDITABLE_COLUMNS


def test_to_csv_row_round_trips_through_real_csv_writer(live_product):
    row = live_product.to_csv_row()
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerow(row)
    buf.seek(0)
    read_back = next(csv.DictReader(buf))
    assert read_back["title"] == "Magnesium Glycinate"
    assert read_back["tags"] == "magnesium, minerals"
    # Only the manual collection should appear, never the automated one.
    assert read_back["collections"] == "Nutrition & Vitality"


def test_parse_tags_strips_and_drops_empty():
    assert parse_tags(" magnesium ,  , sleep") == ["magnesium", "sleep"]


def test_parse_collection_titles_uses_pipe_separator():
    assert parse_collection_titles("Shop All Products | Sleep & Recovery |  ") == [
        "Shop All Products",
        "Sleep & Recovery",
    ]


def test_clear_sentinel_semantics():
    assert is_clear_sentinel("__CLEAR__")
    assert is_clear_sentinel("  __CLEAR__  ")
    assert not is_clear_sentinel("")
    assert not is_clear_sentinel("some value")
    assert CLEAR_SENTINEL == "__CLEAR__"


def test_is_collective_detects_tag_case_insensitively(live_product):
    assert live_product.is_collective is False
    tagged = dataclasses.replace(live_product, tags=[*live_product.tags, "Shopify Collective"])
    assert tagged.is_collective is True
    tagged_lower = dataclasses.replace(live_product, tags=["shopify collective"])
    assert tagged_lower.is_collective is True


def test_variant_caution_ignores_pack_size_only_variance(live_product):
    variants = [
        VariantRef(id="v1", title="30 Capsules", sku="A30", barcode="", options=(("Size", "30 Capsules"),)),
        VariantRef(id="v2", title="60 Capsules", sku="A60", barcode="", options=(("Size", "60 Capsules"),)),
    ]
    product = dataclasses.replace(live_product, variants=variants)
    assert product.variant_regulatory_caution == ""


def test_variant_caution_flags_flavor_variance(live_product):
    variants = [
        VariantRef(id="v1", title="Vanilla", sku="A1", barcode="", options=(("Flavor", "Vanilla"),)),
        VariantRef(id="v2", title="Chocolate", sku="A2", barcode="", options=(("Flavor", "Chocolate"),)),
    ]
    product = dataclasses.replace(live_product, variants=variants)
    caution = product.variant_regulatory_caution
    assert "flavour" in caution.lower()
    assert "Vanilla" in caution and "Chocolate" in caution


def test_variant_caution_flags_strength_variance(live_product):
    variants = [
        VariantRef(id="v1", title="250mg", sku="A1", barcode="", options=(("Strength", "250mg"),)),
        VariantRef(id="v2", title="500mg", sku="A2", barcode="", options=(("Strength", "500mg"),)),
    ]
    product = dataclasses.replace(live_product, variants=variants)
    caution = product.variant_regulatory_caution
    assert "strength" in caution.lower() or "dose" in caution.lower()
    assert "250" in caution and "500" in caution


def test_editable_hash_changes_only_when_editable_fields_change(live_product):
    row = live_product.to_csv_row()
    same_row = live_product.to_csv_row()
    assert row["editable_fields_hash"] == same_row["editable_fields_hash"]

    edited = dict(row)
    edited["title"] = "A different title"
    assert compute_editable_hash(edited) != row["editable_fields_hash"]

    # Changing a read-only reference field must NOT change the hash.
    protected_only = dict(row)
    protected_only["sku_reference"] = "SOMETHING-ELSE"
    assert compute_editable_hash(protected_only) == row["editable_fields_hash"]
