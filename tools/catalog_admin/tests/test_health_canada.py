from __future__ import annotations

import httpx
import respx

from catalog_admin.enrichment.health_canada import BASE_URL, LNHPDClient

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
