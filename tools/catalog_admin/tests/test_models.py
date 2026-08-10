from __future__ import annotations

import csv
import io

from catalog_admin.models import (
    CSV_COLUMNS,
    CLEAR_SENTINEL,
    EDITABLE_COLUMNS,
    READONLY_COLUMNS,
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
