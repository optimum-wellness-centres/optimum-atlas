from __future__ import annotations

from catalog_admin.diff import compute_diff
from tests.conftest import make_row


def test_blank_cell_means_unchanged(live_product, collection_map):
    row = make_row(live_product)  # every editable cell is the unedited export value
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    assert result.changes[0].has_changes is False


def test_tag_diff_computes_additions_and_removals(live_product, collection_map):
    row = make_row(live_product, tags="magnesium, sleep")  # was "magnesium, minerals"
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    change = result.changes[0]
    assert change.tag_change.add == ["sleep"]
    assert change.tag_change.remove == ["minerals"]


def test_tag_clear_sentinel_removes_all_existing_tags(live_product, collection_map):
    row = make_row(live_product, tags="__CLEAR__")
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    change = result.changes[0]
    assert sorted(change.tag_change.remove) == ["magnesium", "minerals"]
    assert change.tag_change.add == []


def test_collection_diff_add_and_remove(live_product, collection_map):
    # Currently in "Nutrition & Vitality"; CSV asks for Sleep & Recovery + Cognitive Health.
    row = make_row(live_product, collections="Sleep & Recovery | Cognitive Health")
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    change = result.changes[0]
    added_titles = {title for _, title in change.collection_change.add}
    removed_titles = {title for _, title in change.collection_change.remove}
    assert added_titles == {"Sleep & Recovery", "Cognitive Health"}
    assert removed_titles == {"Nutrition & Vitality"}


def test_collection_diff_never_touches_automated_collections(live_product, collection_map):
    # Live product also belongs to an automated collection; editing manual
    # collections must never propose removing the automated one.
    row = make_row(live_product, collections="Sleep & Recovery")
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    change = result.changes[0]
    removed_titles = {title for _, title in change.collection_change.remove}
    assert "Automated Bestsellers" not in removed_titles


def test_metafield_set_and_clear(live_product, collection_map):
    live_with_value = live_product
    live_with_value.metafields["supplement.serving_size"] = "2 capsules"
    row = make_row(
        live_with_value,
        **{
            "supplement.npn": "80123456",
            "supplement.serving_size": "__CLEAR__",
        },
    )
    result = compute_diff([row], collection_map, {live_with_value.product_id: live_with_value})
    changes = {mc.full_key: mc for mc in result.changes[0].metafield_changes}
    assert changes["supplement.npn"].action == "set"
    assert changes["supplement.npn"].new_value == "80123456"
    assert changes["supplement.serving_size"].action == "clear"


def test_clearing_an_already_empty_metafield_is_a_no_op(live_product, collection_map):
    row = make_row(live_product, **{"supplement.npn": "__CLEAR__"})  # already blank live
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    assert result.changes[0].metafield_changes == []


def test_description_change_detected(live_product, collection_map):
    row = make_row(live_product, description_html="<p>Rewritten by LLM.</p>")
    result = compute_diff([row], collection_map, {live_product.product_id: live_product})
    field_names = {fc.field for fc in result.changes[0].field_changes}
    assert "description_html" in field_names


def test_invalid_rows_are_excluded_from_diffed_changes(live_product, collection_map):
    row = make_row(live_product, shopify_product_id="garbage-id")
    result = compute_diff([row], collection_map, {})
    assert result.changes == []  # nothing to diff without a resolvable live product
    assert result.validation.errors  # but it's still reported as a validation error
