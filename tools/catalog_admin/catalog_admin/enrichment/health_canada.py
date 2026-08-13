"""Health Canada Licensed Natural Health Products Database (LNHPD) client.

Verified live against the real API before writing this (not assumed from
docs alone — see conversation record): free, no authentication, updated
nightly. Base URL and shapes confirmed 2026-08-11:

    https://health-products.canada.ca/api/natural-licences/

Lookup is a two-step process:
1. GET productlicence/?id=<8-digit NPN>  -> resolves to an internal lnhpd_id
   (plus product_name, company_name, dosage_form). Returns a bare JSON list,
   empty if the NPN doesn't exist.
2. GET {medicinalingredient,nonmedicinalingredient,productdose,
   productpurpose,productrisk}/?id=<lnhpd_id> -> the regulated details.
   Response shape is inconsistent across endpoints (some wrap in
   {"metadata":..., "data":[...]}, others return a bare list) — handled
   uniformly by _unwrap().

There is no product-name/company-name search parameter on this API (only
lookup by known licence number or lnhpd_id) — so this client can only ever
resolve a product Atlas ALREADY has (or can extract) an NPN for. Matching
an unknown product to Health Canada by name/brand alone would require the
separate bulk data extract and a fuzzy-matching pipeline, which is
deliberately out of scope here rather than risking a wrong match.
"""
from __future__ import annotations

import time
from datetime import datetime, timezone
from typing import Any

import httpx

from catalog_admin.enrichment.models import RegulatoryRecord

BASE_URL = "https://health-products.canada.ca/api/natural-licences"
MAX_ATTEMPTS = 3
BASE_BACKOFF_SECONDS = 1.0


class HealthCanadaAPIError(Exception):
    pass


def _unwrap(payload: Any) -> list[dict[str, Any]]:
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and "data" in payload:
        return payload["data"]
    return []


# Health Canada's `quantity_unit_of_measure` spells units out in full (e.g.
# "milligrams") while `potency_unit_of_measure` abbreviates (e.g. "mg") —
# normalized here so a product's ingredient list doesn't mix both styles
# depending on which field happened to be populated for each entry.
_UNIT_ABBREVIATIONS = {
    "milligrams": "mg", "milligram": "mg",
    "micrograms": "mcg", "microgram": "mcg",
    "grams": "g", "gram": "g",
    "kilograms": "kg", "kilogram": "kg",
    "millilitres": "mL", "millilitre": "mL", "milliliters": "mL", "milliliter": "mL",
    "litres": "L", "litre": "L", "liters": "L", "liter": "L",
    "international units": "IU",
}


def _normalize_unit(unit: str) -> str:
    return _UNIT_ABBREVIATIONS.get(unit.strip().lower(), unit)


def _ingredient_measure(item: dict[str, Any]) -> tuple[Any, str, str]:
    potency = item.get("potency_amount")
    potency_unit = _normalize_unit((item.get("potency_unit_of_measure") or "").strip())
    quantity = item.get("quantity")
    quantity_unit = _normalize_unit((item.get("quantity_unit_of_measure") or "").strip())
    constituent = (item.get("potency_constituent") or "").strip()

    # A percentage potency is a standardization, not the ingredient dose.
    # LNHPD commonly represents a 200 mg herbal extract standardized to 4%
    # as quantity=200 mg, potency=4%. Showing only "4%" drops the real dose.
    if potency and potency_unit.startswith("%") and quantity:
        detail = f"standardized to {potency:g}{potency_unit}"
        if constituent:
            detail += f" {constituent}"
        return quantity, quantity_unit, detail
    if potency:
        return potency, potency_unit, ""
    return quantity, quantity_unit, ""


def _format_medicinal_ingredient(item: dict[str, Any]) -> str:
    name = item.get("ingredient_name") or item.get("ingredient_Text") or "Unknown ingredient"
    constituent = (item.get("potency_constituent") or "").strip()
    source = (item.get("source_material") or "").strip()

    # Potency (e.g. "Vitamin E ... 10 IU") is the more specific figure when
    # present; quantity (e.g. "Calcium ... 337 mg") is the raw elemental/
    # compound amount and is often the ONLY figure populated for minerals —
    # falling back to name-only here (as an earlier version did) silently
    # dropped real dose data for a large share of mineral ingredients.
    amount, unit, detail = _ingredient_measure(item)

    label = name
    if source and source.lower() != name.lower():
        label = f"{name} ({source})"
    elif constituent and constituent.lower() != name.lower():
        label = f"{name} ({constituent})"

    if not amount:
        return label
    amount_str = f"{amount:g}{(' ' + unit) if unit else ''}"
    if detail:
        amount_str += f" ({detail})"
    return f"{label} - {amount_str}"


def _format_medicinal_ingredients(items: list[dict[str, Any]]) -> str:
    """Format LNHPD rows without presenting repeated source forms as doses.

    LNHPD repeats an ingredient's *total* quantity once for every permitted
    source material. For example, a 40 mg magnesium blend can arrive as four
    rows that each say 40 mg, one per magnesium form. Rendering those rows
    independently looks like 160 mg. Group equal name/amount/unit rows and
    list their sources together so the total is represented once.
    """
    grouped: dict[tuple[str, str, Any, str, str], list[dict[str, Any]]] = {}
    for item in items:
        name = item.get("ingredient_name") or item.get("ingredient_Text") or "Unknown ingredient"
        amount, unit, detail = _ingredient_measure(item)
        key = (str(name).casefold(), str(name), amount, unit, detail)
        grouped.setdefault(key, []).append(item)

    lines: list[str] = []
    for (_, name, amount, unit, detail), group in grouped.items():
        sources = sorted(
            {
                str(item.get("source_material") or "").strip()
                for item in group
                if str(item.get("source_material") or "").strip()
                and str(item.get("source_material") or "").strip().casefold() != name.casefold()
            },
            key=str.casefold,
        )
        constituents = sorted(
            {
                str(item.get("potency_constituent") or "").strip()
                for item in group
                if str(item.get("potency_constituent") or "").strip()
                and str(item.get("potency_constituent") or "").strip().casefold() != name.casefold()
            },
            key=str.casefold,
        )
        qualifiers = sources or constituents
        label = f"{name} ({'; '.join(qualifiers)})" if qualifiers else name
        if not amount:
            lines.append(label)
        else:
            amount_str = f"{amount:g}{(' ' + unit) if unit else ''}"
            if detail:
                amount_str += f" ({detail})"
            lines.append(f"{label} - {amount_str}")
    return "\n".join(lines)


def _format_dose(item: dict[str, Any]) -> str:
    population = item.get("population_type_desc") or "Adults"
    qty = item.get("quantity_dose")
    qty_min = item.get("quantity_dose_minimum")
    qty_max = item.get("quantity_dose_maximum")
    qty_unit = (item.get("uom_type_desc_quantity_dose") or "").strip()
    freq = item.get("frequency")
    freq_min = item.get("frequency_minimum")
    freq_max = item.get("frequency_maximum")
    freq_unit = (item.get("uom_type_desc_frequency") or "").strip()

    bits = [population + ":"]
    if qty:
        bits.append(f"{qty:g} {qty_unit}" if qty_unit else f"{qty:g}")
    elif qty_min and qty_max:
        value = f"{qty_min:g}-{qty_max:g}"
        bits.append(f"{value} {qty_unit}" if qty_unit else value)
    elif qty_min:
        bits.append(f"{qty_min:g} {qty_unit}" if qty_unit else f"{qty_min:g}")
    # frequency count is often 0 even when a frequency unit like "daily" is
    # given (Health Canada data quirk, confirmed against live records) — the
    # unit alone is still meaningful, so don't drop it just because count is 0.
    if freq and freq_unit:
        bits.append(f"{freq:g} {freq_unit}")
    elif freq_min and freq_max and freq_unit:
        bits.append(f"{freq_min:g}-{freq_max:g} {freq_unit}")
    elif freq_min and freq_unit:
        bits.append(f"{freq_min:g} {freq_unit}")
    elif freq_unit:
        bits.append(freq_unit)
    elif freq:
        bits.append(f"{freq:g}")
    return " ".join(bits)


def _format_risk(item: dict[str, Any]) -> str:
    risk_type = (item.get("risk_type_desc") or "").strip()
    text = (item.get("risk_text") or "").strip()
    if risk_type and text:
        return f"{risk_type}: {text}"
    return text


class LNHPDClient:
    """Real Health Canada LNHPD client. Read-only; makes no Shopify calls."""

    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self._http = http_client or httpx.Client(timeout=30.0)
        self._owns_http = http_client is None

    def close(self) -> None:
        if self._owns_http:
            self._http.close()

    def __enter__(self) -> "LNHPDClient":
        return self

    def __exit__(self, *exc_info: object) -> None:
        self.close()

    def _get(self, path: str, params: dict[str, str]) -> Any:
        url = f"{BASE_URL}/{path}/"
        last_exc: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = self._http.get(url, params={**params, "lang": "en", "type": "json"})
            except httpx.RequestError as exc:
                last_exc = exc
                if attempt == MAX_ATTEMPTS:
                    raise HealthCanadaAPIError(f"Network error calling {url}: {exc}") from exc
                time.sleep(BASE_BACKOFF_SECONDS * attempt)
                continue
            if response.status_code >= 500:
                if attempt == MAX_ATTEMPTS:
                    raise HealthCanadaAPIError(f"HTTP {response.status_code} from {url}")
                time.sleep(BASE_BACKOFF_SECONDS * attempt)
                continue
            if response.status_code != 200:
                raise HealthCanadaAPIError(f"HTTP {response.status_code} from {url}: {response.text[:300]}")
            return response.json()
        raise HealthCanadaAPIError(f"Exhausted retries calling {url}") from last_exc

    def lookup_by_npn(self, npn: str) -> RegulatoryRecord | None:
        licence_rows = _unwrap(self._get("productlicence", {"id": npn}))
        if not licence_rows:
            return None
        licence = licence_rows[0]
        lnhpd_id = str(licence["lnhpd_id"])

        medicinal = _unwrap(self._get("medicinalingredient", {"id": lnhpd_id}))
        non_medicinal = _unwrap(self._get("nonmedicinalingredient", {"id": lnhpd_id}))
        dose = _unwrap(self._get("productdose", {"id": lnhpd_id}))
        purpose = _unwrap(self._get("productpurpose", {"id": lnhpd_id}))
        risk = _unwrap(self._get("productrisk", {"id": lnhpd_id}))

        return RegulatoryRecord(
            npn=licence.get("licence_number", npn),
            product_name=licence.get("product_name", ""),
            licence_holder=licence.get("company_name", ""),
            medicinal_ingredients=_format_medicinal_ingredients(medicinal),
            non_medicinal_ingredients=", ".join(
                i.get("ingredient_name", "") for i in non_medicinal if i.get("ingredient_name")
            ),
            recommended_use="\n".join(p.get("purpose", "") for p in purpose if p.get("purpose")),
            recommended_dose="\n".join(_format_dose(d) for d in dose),
            cautions_warnings="\n".join(_format_risk(r) for r in risk if r.get("risk_text")),
            source_url=f"https://health-products.canada.ca/lnhpd-bdpsnh/info?licence={npn}",
            retrieved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
