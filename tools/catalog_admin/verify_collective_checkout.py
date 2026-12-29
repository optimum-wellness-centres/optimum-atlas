"""Verify public Ajax-cart shipping quotes without creating checkout/order data."""
from __future__ import annotations

import json

import httpx

from catalog_admin.config import load_config
from catalog_admin.local_settings import setting


STORE = "https://" + load_config().store_domain
ADDRESS_PARAMS = setting("checkout_destination")
SCENARIOS = setting("checkout_scenarios")
if not isinstance(ADDRESS_PARAMS, dict) or set(ADDRESS_PARAMS) != {
    "shipping_address[zip]", "shipping_address[country]", "shipping_address[province]"
}:
    raise ValueError("Specify the postal code, country and province for the shipping quote")
if not isinstance(SCENARIOS, dict) or not all(
    isinstance(ids, list) and ids and all(type(i) is int and i > 0 for i in ids)
    for ids in SCENARIOS.values()
):
    raise ValueError("Each checkout scenario requires a list of numeric Shopify variant IDs")


def quote(ids: list[int]) -> dict:
    with httpx.Client(
        base_url=STORE,
        follow_redirects=True,
        timeout=60,
        headers={
            "Accept": "application/json",
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.6 Safari/605.1.15"
            ),
        },
    ) as client:
        client.get("/")
        response = client.post("/cart/clear.js")
        if response.status_code >= 400:
            return {
                "cart_clear_status": response.status_code,
                "cart_clear_error": response.text[:200],
            }
        response = client.post(
            "/cart/add.js",
            json={"items": [{"id": variant_id, "quantity": 1} for variant_id in ids]},
        )
        if response.status_code >= 400:
            return {
                "cart_add_status": response.status_code,
                "cart_add_error": response.text[:500],
            }
        cart = response.json()
        response = client.get("/cart/shipping_rates.json", params=ADDRESS_PARAMS)
        if response.status_code >= 400:
            return {
                "cart_add_status": 200,
                "shipping_status": response.status_code,
                "shipping_error": response.text[:500],
            }
        return {
            "cart_add_status": 200,
            "cart_items": len(cart.get("items", [])),
            "shipping_status": 200,
            "shipping_rates": response.json().get("shipping_rates", []),
        }


if __name__ == "__main__":
    print(json.dumps({name: quote(ids) for name, ids in SCENARIOS.items()}, indent=2))
