from __future__ import annotations

import dataclasses

from catalog_admin.models import CollectionMembership
from catalog_admin.enrichment.curated import curated_npn_for, curated_status_for
from catalog_admin.enrichment.models import RegulatoryRecord
from catalog_admin.enrichment.pipeline import (
    SKIPPED_PROTECTED,
    enrich_catalog,
    enrich_product,
    summarize_outcomes,
)
from catalog_admin.enrichment.regulatory_matcher import (
    NEEDS_REVIEW,
    NOT_APPLICABLE,
    SUPPLIER_DATA_ONLY,
    VERIFIED,
)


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
    assert outcome.npn_used == "80123456"
    assert row["supplement.npn"] == ""  # already live; proposal stays idempotent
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


def test_curated_npn_requires_exact_title_and_expected_supplier(live_product):
    product = dataclasses.replace(
        live_product,
        title="MitoVive",
        vendor="Unytii - Suppléments et Produits Naturels",
        product_type="Metagenics",
        metafields={},
    )
    record = _record("80119406")
    row, outcome = enrich_product(product, _FakeHCClient({"80119406": record}))
    assert outcome.status == VERIFIED
    assert outcome.npn_used == "80119406"
    assert "curated manufacturer/supplier research" in row["compliance.verification_notes"]

    wrong_supplier = dataclasses.replace(product, vendor="Unrelated", product_type="Powder")
    row, outcome = enrich_product(wrong_supplier, _FakeHCClient({"80119406": record}))
    assert outcome.status == NEEDS_REVIEW
    assert row["supplement.npn"] == ""


def test_curated_xpn_import_requires_lift_vendor(live_product):
    product = dataclasses.replace(
        live_product,
        title="Pro Joint Support",
        vendor="LIFT Nutrition",
        product_type="Natural Supplements",
        metafields={},
    )
    record = _record("80060294")
    row, outcome = enrich_product(product, _FakeHCClient({"80060294": record}))
    assert outcome.status == VERIFIED
    assert outcome.npn_used == "80060294"

    wrong_vendor = dataclasses.replace(product, vendor="Unrelated")
    row, outcome = enrich_product(wrong_vendor, _FakeHCClient({"80060294": record}))
    assert outcome.status == NEEDS_REVIEW
    assert row["supplement.npn"] == ""


def test_curated_food_status_requires_exact_title_and_vendor(live_product):
    product = dataclasses.replace(
        live_product,
        title="Greenhouse Glow Wellness Shot for Collagen",
        vendor="Optimum Mind & Movement Collective",
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"compliance.regulatory_status": NEEDS_REVIEW},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == NOT_APPLICABLE
    assert row["compliance.regulatory_status"] == NOT_APPLICABLE
    assert "conventional food" in row["compliance.verification_notes"]

    wrong_vendor = dataclasses.replace(product, vendor="Unrelated")
    assert curated_status_for(wrong_vendor) is None
    row, outcome = enrich_product(wrong_vendor, _FakeHCClient({}))
    assert outcome.status == NEEDS_REVIEW


def test_curated_us_import_is_supplier_data_only(live_product, monkeypatch):
    rules = {'supplier_exceptions': {'Example Vendor': {'Sample Gummies': 'manufacturer'}}}
    monkeypatch.setattr("catalog_admin.local_settings._load", lambda: rules)
    product = dataclasses.replace(
        live_product,
        title="Sample Gummies",
        vendor="Example Vendor",
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"compliance.regulatory_status": NEEDS_REVIEW},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == SUPPLIER_DATA_ONLY
    assert row["compliance.regulatory_status"] == SUPPLIER_DATA_ONLY
    assert "not Health-Canada-verified" in row["compliance.verification_notes"]


def test_additional_curated_npns_remain_supplier_scoped(live_product):
    cases = (
        ("Ashwagandha KSM-66", "LIFT Nutrition", "Natural Supplements", "80120388"),
        ("Glycine", "LIFT Nutrition", "Individual Amino Acids", "80061145"),
        ("Creatine + Electrolytes", "LIFT Nutrition", "Creatine", "80145066"),
        ("Men's Multi", "LIFT Nutrition", "Multivitamins", "80105619"),
        ("Prenatal Multi", "LIFT Nutrition", "Multivitamins", "80106789"),
        ("EAA", "LIFT Nutrition", "EAA", "80129923"),
        ("Beef Protein", "LIFT Nutrition", "Beef Protein", "80147267"),
        ("Electrolytes", "LIFT Nutrition", "Sports Hydration", "80134821"),
        ("Pre HD Ultra", "LIFT Nutrition", "Stimulant Pre-Workout", "80108311"),
        ("Optimum Relief Cream", "Optimum Mind & Movement Collective", "", "80133102"),
        ("Motion Medicine", "Optimum Mind & Movement Collective", "", "80044507"),
        ("Motion Medicine - 500g", "Optimum Mind & Movement Collective", "", "80044507"),
        (
            "PhytoMulti Multivitamin Capsules",
            "Unytii - Suppléments et Produits Naturels",
            "Metagenics",
            "80087963",
        ),
        (
            "Ceralin Forte",
            "Unytii - Suppléments et Produits Naturels",
            "Metagenics",
            "80047901",
        ),
    )
    for title, vendor, product_type, npn in cases:
        product = dataclasses.replace(
            live_product,
            title=title,
            vendor=vendor,
            product_type=product_type,
        )
        assert curated_npn_for(product) == npn
        assert curated_npn_for(dataclasses.replace(product, vendor="Unrelated", product_type="")) is None


def test_new_xymogen_and_eversio_npns_are_exact_and_supplier_scoped(live_product):
    cases = (
        ("GlutAloeMine", "Xymogen", "80069609"),
        ("Opti GHI Sugar and Stevia Free Vanilla Delight", "Xymogen", "80061157"),
        ("CurcuPlex-95", "Xymogen", "80067633"),
        ("Glucoraphanin Plus Myrosinase", "Xymogen", "80138158"),
        ("Antioxidant Activator 30 Capsules (Nrf2 Gene-R8)", "Xymogen", "80100604"),
        ("ActivNutrients", "Xymogen", "80117021"),
        ("Glycinate de fer", "Xymogen", "80025296"),
        ("Lion's Mane (FOCUS Now)", "Eversio Wellness", "80108580"),
        ("4 Mushroom Blend (BALANCE Blend)", "Eversio Wellness", "80117369"),
        ("5 Mushroom Blend", "Eversio Wellness", "80139417"),
        ("Maitake - Extrait 8:1", "Eversio Wellness", "80141116"),
        ("3 Mushroom Blend (Avant AWAKEN Blend)", "Eversio Wellness", "80127390"),
    )
    for title, product_type, npn in cases:
        product = dataclasses.replace(
            live_product,
            title=title,
            vendor="Unytii - Suppléments et Produits Naturels",
            product_type=product_type,
        )
        assert curated_npn_for(product) == npn
        assert curated_npn_for(
            dataclasses.replace(product, vendor="Unrelated", product_type="Unrelated")
        ) is None


def test_curated_npn_aliases_survive_title_cleanup(live_product):
    cases = (
        ("Opti-GHI Sugar- & Stevia-Free Vanilla Delight", "Xymogen", "80061157"),
        ("Antioxidant Activator (formerly Nrf2 Gene-R8)", "Xymogen", "80100604"),
        ("Iron Glycinate", "Xymogen", "80025296"),
        ("4 Mushroom Blend (The Balance Blend)", "Eversio Wellness", "80117369"),
        ("5 Mushroom Blend (The Metabolic Blend)", "Eversio Wellness", "80139417"),
        ("Maitake - 8:1 Extract", "Eversio Wellness", "80141116"),
        ("3 Mushroom Blend (The Awaken Blend)", "Eversio Wellness", "80127390"),
    )
    for title, product_type, npn in cases:
        product = dataclasses.replace(
            live_product,
            title=title,
            vendor="Unytii - Suppléments et Produits Naturels",
            product_type=product_type,
        )
        assert curated_npn_for(product) == npn


def test_unverified_therapeutic_topical_is_supplier_data_only(live_product, monkeypatch):
    rules = {'supplier_exceptions': {'Example Vendor': {'Sample Topical': 'review'}}}
    monkeypatch.setattr("catalog_admin.local_settings._load", lambda: rules)
    product = dataclasses.replace(
        live_product,
        title="Sample Topical",
        vendor="Example Vendor",
        category="Health & Beauty > Personal Care",
        product_type="",
        metafields={"compliance.regulatory_status": NOT_APPLICABLE},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == SUPPLIER_DATA_ONLY
    assert row["compliance.regulatory_status"] == SUPPLIER_DATA_ONLY
    assert "no exact Canadian NPN" in row["compliance.verification_notes"]


def test_curated_licensed_topical_bypasses_supplement_category_heuristic(live_product):
    product = dataclasses.replace(
        live_product,
        title="Optimum Relief Cream",
        vendor="Optimum Mind & Movement Collective",
        category="Health & Beauty > Personal Care",
        product_type="",
        tags=["pain relief", "topical"],
        metafields={"compliance.regulatory_status": NOT_APPLICABLE},
    )
    record = dataclasses.replace(_record("80133102"), product_name="Optimum Relief")
    row, outcome = enrich_product(product, _FakeHCClient({"80133102": record}))
    assert outcome.status == VERIFIED
    assert outcome.npn_used == "80133102"
    assert row["supplement.npn"] == "80133102"


def test_existing_verified_product_preserves_human_audit_note(live_product):
    product = dataclasses.replace(
        live_product,
        metafields={
            "supplement.npn": "80123456",
            "compliance.regulatory_status": VERIFIED,
            "compliance.verification_notes": "Human-verified against the bottle label.",
        },
    )
    row, outcome = enrich_product(product, _FakeHCClient({"80123456": _record()}))
    assert outcome.note == "Human-verified against the bottle label."
    assert row["compliance.verification_notes"] == ""


def test_existing_regulatory_lines_ignore_source_api_order(live_product):
    record = dataclasses.replace(
        _record(), medicinal_ingredients="Magnesium - 100 mg\nZinc - 5 mg"
    )
    product = dataclasses.replace(
        live_product,
        metafields={
            "supplement.npn": "80123456",
            "supplement.medicinal_ingredients": "Zinc - 5 mg\nMagnesium - 100 mg",
            "compliance.regulatory_status": VERIFIED,
        },
    )
    row, _ = enrich_product(product, _FakeHCClient({"80123456": record}))
    assert row["supplement.medicinal_ingredients"] == ""


def test_vendor_is_reproducibly_classified_supplier_data_only(live_product, monkeypatch):
    rules = {'supplier_rule': {'title_prefix': 'Sample', 'vendor': 'Example Vendor'}}
    monkeypatch.setattr("catalog_admin.local_settings._load", lambda: rules)
    product = dataclasses.replace(
        live_product,
        title="Sample Creatine",
        vendor="Example Vendor",
        metafields={},
    )
    row, outcome = enrich_product(product, _FakeHCClient({}))
    assert outcome.status == SUPPLIER_DATA_ONLY
    assert row["compliance.regulatory_status"] == SUPPLIER_DATA_ONLY
    assert "not Health-Canada-verified" in row["compliance.verification_notes"]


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


def test_french_lnhpd_text_is_never_proposed(live_product):
    french = dataclasses.replace(
        _record(),
        cautions_warnings=(
            "Cautions and Warnings: Consulter un praticien de soins de santé avant "
            "d'en faire l'usage si vous êtes enceinte ou si vous allaitez."
        ),
    )
    product = dataclasses.replace(
        live_product,
        category="Health & Beauty > Vitamins & Supplements",
        metafields={"supplement.npn": "80123456"},
    )
    row, outcome = enrich_product(product, _FakeHCClient({"80123456": french}))
    assert outcome.status == VERIFIED
    assert row["supplement.cautions_warnings"] == ""  # blank = leave live value alone
    assert row["supplement.recommended_use"] == "Helps support normal muscle function."
    assert "supplement.cautions_warnings" in outcome.note
