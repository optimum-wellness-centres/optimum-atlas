from __future__ import annotations

import dataclasses

from catalog_admin.models import CollectionMembership
from catalog_admin.validators import Severity, validate
from tests.conftest import make_row


def test_valid_row_produces_no_errors(live_product, collection_map):
    row = make_row(live_product)
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert report.errors == []


def test_duplicate_product_id_is_an_error(live_product, collection_map):
    row = make_row(live_product)
    report = validate([row, dict(row)], collection_map, {live_product.product_id: live_product})
    dup_errors = [i for i in report.errors if "Duplicate" in i.message]
    assert len(dup_errors) == 1
    assert dup_errors[0].row_number == 2


def test_malformed_product_id_is_an_error(live_product, collection_map):
    row = make_row(live_product, shopify_product_id="not-a-gid")
    report = validate([row], collection_map, {})
    assert any(i.field == "shopify_product_id" for i in report.errors)


def test_product_no_longer_existing_is_an_error(live_product, collection_map):
    row = make_row(live_product)
    report = validate([row], collection_map, {})  # live_products deliberately empty
    assert any("No product with this ID" in i.message for i in report.errors)


def test_unknown_collection_is_an_error(live_product, collection_map):
    row = make_row(live_product, collections="Totally Made Up Collection")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "collections" and "No collection titled" in i.message for i in report.errors)


def test_automated_collection_is_rejected(live_product, collection_map):
    row = make_row(live_product, collections="Automated Bestsellers")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "collections" and "smart/automated" in i.message for i in report.errors)


def test_npn_must_be_exactly_eight_digits(live_product, collection_map):
    bad = make_row(live_product, **{"supplement.npn": "1234"})
    report = validate([bad], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "supplement.npn" for i in report.errors)

    good = make_row(live_product, **{"supplement.npn": "80123456"})
    report = validate([good], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "supplement.npn" for i in report.errors)


def test_npn_blank_and_clear_sentinel_are_both_valid(live_product, collection_map):
    for value in ("", "__CLEAR__"):
        row = make_row(live_product, **{"supplement.npn": value})
        report = validate([row], collection_map, {live_product.product_id: live_product})
        assert not any(i.field == "supplement.npn" for i in report.errors)


def test_regulatory_status_must_be_a_known_choice(live_product, collection_map):
    bad = make_row(live_product, **{"compliance.regulatory_status": "Probably Fine"})
    report = validate([bad], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "compliance.regulatory_status" for i in report.errors)

    good = make_row(live_product, **{"compliance.regulatory_status": "Needs review"})
    report = validate([good], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "compliance.regulatory_status" for i in report.errors)


def test_regulatory_source_must_be_a_valid_url(live_product, collection_map):
    bad = make_row(live_product, **{"compliance.regulatory_source": "not a url"})
    report = validate([bad], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "compliance.regulatory_source" for i in report.errors)

    good = make_row(
        live_product, **{"compliance.regulatory_source": "https://health-products.canada.ca/lnhpd-bdpsnh/"}
    )
    report = validate([good], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "compliance.regulatory_source" for i in report.errors)


def test_last_verified_must_be_iso_date(live_product, collection_map):
    bad = make_row(live_product, **{"compliance.last_verified": "August 10th"})
    report = validate([bad], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "compliance.last_verified" for i in report.errors)

    good = make_row(live_product, **{"compliance.last_verified": "2026-08-10"})
    report = validate([good], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "compliance.last_verified" for i in report.errors)


def test_protected_field_tamper_fails_validation(live_product, collection_map):
    row = make_row(live_product, sku_reference="TAMPERED-SKU")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    # Reported both as a protected-field change (for the diff summary's
    # dedicated count) AND as a blocking validation error — an attempted
    # change to a read-only reference field must fail validation, not just
    # be noted.
    assert len(report.protected_field_changes) == 1
    assert report.protected_field_changes[0].field == "sku_reference"
    assert any(
        i.field == "sku_reference" and "protected/read-only" in i.message for i in report.errors
    )


def test_stale_product_detected_when_live_updated_at_differs(live_product, collection_map):
    row = make_row(live_product, shopify_updated_at="2020-01-01T00:00:00Z")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert len(report.stale_products) == 1
    assert report.stale_products[0].live_updated_at == live_product.updated_at


def test_not_stale_when_updated_at_matches(live_product, collection_map):
    row = make_row(live_product)  # exported updated_at == live updated_at
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert report.stale_products == []


def test_stale_detected_via_hash_even_when_updated_at_matches(live_product, collection_map):
    # Simulates a case where updatedAt didn't change but an editable field
    # did (or the export/live snapshot otherwise diverged) — the hash check
    # is a second, independent signal, not just a duplicate of updatedAt.
    row = make_row(live_product, editable_fields_hash="not-the-real-hash")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert len(report.stale_products) == 1
    assert report.stale_products[0].reason == "editable_fields_hash"


def test_not_stale_when_hash_and_updated_at_both_match(live_product, collection_map):
    row = make_row(live_product)
    assert row["editable_fields_hash"] == live_product.to_csv_row()["editable_fields_hash"]
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert report.stale_products == []


def test_title_over_shopify_limit_is_an_error(live_product, collection_map):
    row = make_row(live_product, title="x" * 300)
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "title" and i.severity == Severity.ERROR for i in report.errors)


def test_protected_collection_product_blocks_any_edit(live_product, collection_map):
    mva_product = dataclasses.replace(
        live_product,
        collections=[
            *live_product.collections,
            CollectionMembership(
                id="gid://shopify/Collection/500", title="MVA & WCB Packages", is_manual=True
            ),
        ],
    )
    row = make_row(mva_product, title="A new title an LLM proposed")
    report = validate([row], collection_map, {mva_product.product_id: mva_product})
    assert any(
        i.field == "title" and "protected collection" in i.message for i in report.errors
    )


def test_protected_collection_product_allows_blank_row(live_product, collection_map):
    from catalog_admin.collections import CollectionInfo, CollectionMap

    mva_product = dataclasses.replace(
        live_product,
        collections=[
            CollectionMembership(
                id="gid://shopify/Collection/500", title="MVA & WCB Packages", is_manual=True
            )
        ],
    )
    map_with_mva = CollectionMap(
        [
            *collection_map.all,
            CollectionInfo(
                id="gid://shopify/Collection/500",
                title="MVA & WCB Packages",
                handle="mva-wcb-packages",
                is_manual=True,
            ),
        ]
    )
    row = make_row(mva_product)  # unedited export: every editable cell equals current value
    report = validate([row], map_with_mva, {mva_product.product_id: mva_product})
    assert report.errors == []


def test_unprotected_product_is_unaffected_by_protected_collection_check(live_product, collection_map):
    row = make_row(live_product, title="Ordinary edit")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert not any("protected collection" in i.message for i in report.errors)


def test_well_formed_html_passes(live_product, collection_map):
    row = make_row(
        live_product,
        description_html="<p>A <strong>great</strong> product.</p><ul><li>One</li><li>Two</li></ul>",
    )
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "description_html" for i in report.errors)


def test_html_with_void_elements_passes(live_product, collection_map):
    row = make_row(live_product, description_html="<p>Line one<br>Line two</p><img src='x.jpg'><hr>")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert not any(i.field == "description_html" for i in report.errors)


def test_unclosed_tag_is_an_error(live_product, collection_map):
    row = make_row(live_product, description_html="<p>Unclosed paragraph <strong>bold text")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "description_html" and i.severity == Severity.ERROR for i in report.errors)


def test_mismatched_closing_tag_is_an_error(live_product, collection_map):
    row = make_row(live_product, description_html="<p><strong>bold</p></strong>")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "description_html" for i in report.errors)


def test_stray_closing_tag_is_an_error(live_product, collection_map):
    row = make_row(live_product, description_html="<p>Fine</p></div>")
    report = validate([row], collection_map, {live_product.product_id: live_product})
    assert any(i.field == "description_html" for i in report.errors)


def test_blank_and_clear_description_html_skip_html_check(live_product, collection_map):
    for value in ("", "__CLEAR__"):
        row = make_row(live_product, description_html=value)
        report = validate([row], collection_map, {live_product.product_id: live_product})
        assert not any(i.field == "description_html" for i in report.errors)
