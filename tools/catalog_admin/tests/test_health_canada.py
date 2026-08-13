from __future__ import annotations

import httpx
import respx

from catalog_admin.enrichment.health_canada import (
    BASE_URL,
    LNHPDClient,
    _format_dose,
    _format_medicinal_ingredient,
    _format_medicinal_ingredients,
)

LICENCE_ROW = [{
    "lnhpd_id": 3894930, "licence_number": "02096870", "product_name": "Primanol",
    "company_name": "Jamieson Laboratories Ltd.",
}]
MEDICINAL = {"metadata": {}, "data": [
    {"ingredient_name": "Borago officinalis", "potency_amount": 140.0,
     "potency_unit_of_measure": "mg", "potency_constituent": "Cis-Linoleic Acid"},
]}
NON_MEDICINAL = [{"ingredient_name": "Glycerin"}, {"ingredient_name": "Gelatin"}]
DOSE = [{"population_type_desc": "Adults", "quantity_dose": 3.0,
         "uom_type_desc_quantity_dose": "capsule", "frequency": 0.0,
         "uom_type_desc_frequency": "daily"}]
PURPOSE = {"metadata": {}, "data": [{"purpose": "Source of essential fatty acids."}]}
RISK = {"metadata": {}, "data": [
    {"risk_type_desc": "Cautions and Warnings", "risk_text": "Consult a physician if pregnant."}
]}


@respx.mock
def test_lookup_by_npn_assembles_full_record():
    respx.get(f"{BASE_URL}/productlicence/").mock(return_value=httpx.Response(200, json=LICENCE_ROW))
    respx.get(f"{BASE_URL}/medicinalingredient/").mock(return_value=httpx.Response(200, json=MEDICINAL))
    respx.get(f"{BASE_URL}/nonmedicinalingredient/").mock(return_value=httpx.Response(200, json=NON_MEDICINAL))
    respx.get(f"{BASE_URL}/productdose/").mock(return_value=httpx.Response(200, json=DOSE))
    respx.get(f"{BASE_URL}/productpurpose/").mock(return_value=httpx.Response(200, json=PURPOSE))
    respx.get(f"{BASE_URL}/productrisk/").mock(return_value=httpx.Response(200, json=RISK))

    with LNHPDClient() as client:
        record = client.lookup_by_npn("02096870")

    assert record is not None
    assert record.npn == "02096870"
    assert record.product_name == "Primanol"
    assert "Borago officinalis" in record.medicinal_ingredients
    assert "140 mg" in record.medicinal_ingredients
    assert record.non_medicinal_ingredients == "Glycerin, Gelatin"
    assert "3 capsule daily" in record.recommended_dose
    assert "essential fatty acids" in record.recommended_use
    assert "Consult a physician" in record.cautions_warnings
    assert record.source_url == "https://health-products.canada.ca/lnhpd-bdpsnh/info?licence=02096870"


@respx.mock
def test_lookup_by_npn_returns_none_when_not_found():
    respx.get(f"{BASE_URL}/productlicence/").mock(return_value=httpx.Response(200, json=[]))
    with LNHPDClient() as client:
        assert client.lookup_by_npn("99999999") is None


def test_format_dose_uses_minimum_and_maximum_range():
    item = {
        "population_type_desc": "Men",
        "quantity_dose": 0.0,
        "quantity_dose_minimum": 2.0,
        "quantity_dose_maximum": 3.0,
        "uom_type_desc_quantity_dose": "capsule",
        "frequency": 1.0,
        "uom_type_desc_frequency": "daily",
    }
    assert _format_dose(item) == "Men: 2-3 capsule 1 daily"


def test_format_medicinal_ingredient_falls_back_to_quantity_when_no_potency():
    # Regression: minerals like calcium/phosphorus often have potency_amount
    # == 0 but a real dose in `quantity` — silently dropping to name-only
    # loses real data that's actually present in Health Canada's response.
    item = {
        "ingredient_name": "Calcium", "potency_amount": 0.0, "potency_unit_of_measure": "",
        "potency_constituent": "", "quantity": 337.0, "quantity_unit_of_measure": "milligrams",
        "source_material": "Durapatite",
    }
    assert _format_medicinal_ingredient(item) == "Calcium (Durapatite) - 337 mg"


def test_format_medicinal_ingredient_distinguishes_source_material():
    # Two entries for the same ingredient name with different sources (e.g.
    # calcium contributed by two different compounds) must not collapse
    # into indistinguishable duplicate lines.
    item_a = {"ingredient_name": "Phosphorus", "quantity": 174.0,
              "quantity_unit_of_measure": "milligrams", "source_material": "Durapatite"}
    item_b = {"ingredient_name": "Phosphorus", "quantity": 174.0,
              "quantity_unit_of_measure": "milligrams", "source_material": "Calcium phosphate dibasic"}
    assert _format_medicinal_ingredient(item_a) != _format_medicinal_ingredient(item_b)


def test_format_medicinal_ingredient_prefers_potency_over_quantity():
    item = {
        "ingredient_name": "Vitamin E", "potency_amount": 10.0, "potency_unit_of_measure": "IU",
        "potency_constituent": "Vitamin E", "quantity": 6.7, "quantity_unit_of_measure": "mg",
    }
    assert _format_medicinal_ingredient(item) == "Vitamin E - 10 IU"


def test_format_medicinal_ingredient_keeps_dose_for_percent_standardization():
    item = {
        "ingredient_name": "Panax ginseng",
        "quantity": 200.0,
        "quantity_unit_of_measure": "mg",
        "potency_amount": 4.0,
        "potency_unit_of_measure": "%",
        "potency_constituent": "Total ginsenosides",
        "source_material": "Panax ginseng - root",
    }
    assert _format_medicinal_ingredient(item) == (
        "Panax ginseng (Panax ginseng - root) - 200 mg "
        "(standardized to 4% Total ginsenosides)"
    )


def test_format_medicinal_ingredients_groups_repeated_total_across_sources():
    items = [
        {
            "ingredient_name": "Magnesium",
            "quantity": 40.0,
            "quantity_unit_of_measure": "mg",
            "source_material": source,
        }
        for source in ("Magnesium oxide", "Magnesium bisglycinate", "Magnesium citrate")
    ]
    assert _format_medicinal_ingredients(items) == (
        "Magnesium (Magnesium bisglycinate; Magnesium citrate; Magnesium oxide) - 40 mg"
    )


def test_format_medicinal_ingredients_keeps_distinct_amounts_separate():
    items = [
        {
            "ingredient_name": "Fish oil",
            "quantity": 270.0,
            "quantity_unit_of_measure": "mg",
            "source_material": "Anchovy",
        },
        {
            "ingredient_name": "Fish oil",
            "quantity": 607.5,
            "quantity_unit_of_measure": "mg",
            "source_material": "Anchovy",
        },
    ]
    assert _format_medicinal_ingredients(items).splitlines() == [
        "Fish oil (Anchovy) - 270 mg",
        "Fish oil (Anchovy) - 607.5 mg",
    ]
