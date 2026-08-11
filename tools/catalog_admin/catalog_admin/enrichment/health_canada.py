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


def _format_medicinal_ingredient(item: dict[str, Any]) -> str:
    name = item.get("ingredient_name") or item.get("ingredient_Text") or "Unknown ingredient"
    amount = item.get("potency_amount")
    unit = (item.get("potency_unit_of_measure") or "").strip()
    constituent = (item.get("potency_constituent") or "").strip()

    if not amount:
        return name

    amount_str = f"{amount:g}{(' ' + unit) if unit else ''}"
    if constituent and constituent.lower() != name.lower():
        return f"{name} ({constituent}) - {amount_str}"
    return f"{name} - {amount_str}"


def _format_dose(item: dict[str, Any]) -> str:
    population = item.get("population_type_desc") or "Adults"
    qty = item.get("quantity_dose")
    qty_unit = (item.get("uom_type_desc_quantity_dose") or "").strip()
    freq = item.get("frequency")
    freq_unit = (item.get("uom_type_desc_frequency") or "").strip()

    bits = [population + ":"]
    if qty:
        bits.append(f"{qty:g} {qty_unit}" if qty_unit else f"{qty:g}")
    # frequency count is often 0 even when a frequency unit like "daily" is
    # given (Health Canada data quirk, confirmed against live records) — the
    # unit alone is still meaningful, so don't drop it just because count is 0.
    if freq and freq_unit:
        bits.append(f"{freq:g} {freq_unit}")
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
            medicinal_ingredients="\n".join(_format_medicinal_ingredient(i) for i in medicinal),
            non_medicinal_ingredients=", ".join(
                i.get("ingredient_name", "") for i in non_medicinal if i.get("ingredient_name")
            ),
            recommended_use="\n".join(p.get("purpose", "") for p in purpose if p.get("purpose")),
            recommended_dose="\n".join(_format_dose(d) for d in dose),
            cautions_warnings="\n".join(_format_risk(r) for r in risk if r.get("risk_text")),
            source_url=f"https://health-products.canada.ca/lnhpd-bdpsnh/info?licence={npn}",
            retrieved_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )
