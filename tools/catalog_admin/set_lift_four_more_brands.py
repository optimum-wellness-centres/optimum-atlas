"""Assign consumer-brand metaobjects to four late LIFT imports.

Dry-run by default. ``--commit`` writes a JSON backup before setting
``custom.brand``. ``--rollback <backup>`` restores the exact previous values.
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient
from catalog_admin.local_settings import shopify_id


PRODUCT_BRANDS = {
    shopify_id("Product", "lift_four_more_updates_product_01"): (
        "SUKU Vitamins", shopify_id("Metaobject", "lift_four_more_brands_metaobject_01")
    ),
    shopify_id("Product", "lift_four_more_updates_product_02"): (
        "SUKU Vitamins", shopify_id("Metaobject", "lift_four_more_brands_metaobject_01")
    ),
    shopify_id("Product", "lift_four_more_updates_product_03"): (
        "Believe Supplements", shopify_id("Metaobject", "lift_four_more_brands_metaobject_02")
    ),
    shopify_id("Product", "lift_four_more_updates_product_04"): (
        "Nova Pharma", shopify_id("Metaobject", "lift_four_more_brands_metaobject_03")
    ),
}
BACKUP_DIR = Path(__file__).parent / "output" / "backups"

PRODUCT_QUERY = """
query LiftFourMoreProductBrand($id: ID!) {
  product(id: $id) {
    id
    title
    metafield(namespace: "custom", key: "brand") {
      id
      type
      value
      reference {
        ... on Metaobject { id displayName }
      }
    }
  }
}
"""

METAOBJECT_QUERY = """
query LiftFourMoreBrand($id: ID!) {
  node(id: $id) {
    ... on Metaobject { id type displayName }
  }
}
"""

SET_MUTATION = """
mutation LiftFourMoreSetBrand($metafields: [MetafieldsSetInput!]!) {
  metafieldsSet(metafields: $metafields) {
    metafields { id namespace key value }
    userErrors { field message code }
  }
}
"""

DELETE_MUTATION = """
mutation LiftFourMoreDeleteBrand($metafields: [MetafieldIdentifierInput!]!) {
  metafieldsDelete(metafields: $metafields) {
    deletedMetafields { ownerId namespace key }
    userErrors { field message }
  }
}
"""


def fetch_products(client: ShopifyClient) -> list[dict]:
    products = []
    for product_id in PRODUCT_BRANDS:
        product = client.execute(PRODUCT_QUERY, {"id": product_id})["product"]
        if product is None:
            raise RuntimeError(f"Shopify product not found: {product_id}")
        products.append(product)
    return products


def verify_brand_metaobjects(client: ShopifyClient) -> None:
    for expected_name, metaobject_id in sorted(set(PRODUCT_BRANDS.values())):
        metaobject = client.execute(METAOBJECT_QUERY, {"id": metaobject_id})["node"]
        if not metaobject:
            raise RuntimeError(f"Shopify brand metaobject not found: {metaobject_id}")
        if metaobject["type"] != "product_brand":
            raise RuntimeError(
                f"Unexpected metaobject type for {metaobject_id}: {metaobject['type']!r}"
            )
        if metaobject["displayName"] != expected_name:
            raise RuntimeError(
                f"Unexpected brand for {metaobject_id}: {metaobject['displayName']!r}"
            )


def set_values(client: ShopifyClient, values: list[dict]) -> None:
    if not values:
        return
    result = client.execute(SET_MUTATION, {"metafields": values})["metafieldsSet"]
    if result["userErrors"]:
        raise RuntimeError(f"Shopify rejected custom.brand update: {result['userErrors']}")


def delete_values(client: ShopifyClient, product_ids: list[str]) -> None:
    if not product_ids:
        return
    identifiers = [
        {"ownerId": product_id, "namespace": "custom", "key": "brand"}
        for product_id in product_ids
    ]
    result = client.execute(DELETE_MUTATION, {"metafields": identifiers})["metafieldsDelete"]
    if result["userErrors"]:
        raise RuntimeError(f"Shopify rejected custom.brand rollback: {result['userErrors']}")


def commit(client: ShopifyClient) -> None:
    verify_brand_metaobjects(client)
    products = fetch_products(client)
    backup = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "products": [
            {
                "id": product["id"],
                "title": product["title"],
                "old_type": product["metafield"]["type"] if product["metafield"] else None,
                "old_value": product["metafield"]["value"] if product["metafield"] else None,
            }
            for product in products
        ],
    }
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    backup_path = BACKUP_DIR / f"lift_four_more_brands_{stamp}.json"
    backup_path.write_text(json.dumps(backup, indent=2) + "\n", encoding="utf-8")

    values = []
    for product in products:
        _, metaobject_id = PRODUCT_BRANDS[product["id"]]
        if not product["metafield"] or product["metafield"]["value"] != metaobject_id:
            values.append(
                {
                    "ownerId": product["id"],
                    "namespace": "custom",
                    "key": "brand",
                    "type": "metaobject_reference",
                    "value": metaobject_id,
                }
            )
    set_values(client, values)
    print(f"Set custom.brand on {len(values)} product(s).")
    print(f"Backup: {backup_path}")


def rollback(client: ShopifyClient, backup_path: Path) -> None:
    backup = json.loads(backup_path.read_text(encoding="utf-8"))
    to_set = []
    to_delete = []
    for product in backup["products"]:
        if product["old_value"]:
            to_set.append(
                {
                    "ownerId": product["id"],
                    "namespace": "custom",
                    "key": "brand",
                    "type": product["old_type"] or "metaobject_reference",
                    "value": product["old_value"],
                }
            )
        else:
            to_delete.append(product["id"])
    set_values(client, to_set)
    delete_values(client, to_delete)
    print(f"Restored custom.brand for {len(backup['products'])} product(s) from {backup_path}.")


def main() -> None:
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--commit", action="store_true")
    mode.add_argument("--rollback", type=Path)
    args = parser.parse_args()

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    try:
        if args.rollback:
            rollback(client, args.rollback)
            return
        verify_brand_metaobjects(client)
        products = fetch_products(client)
        for product in products:
            expected_name, _ = PRODUCT_BRANDS[product["id"]]
            current = (
                product["metafield"]["reference"]["displayName"]
                if product["metafield"] else "(empty)"
            )
            print(f"{product['title']}: {current} -> {expected_name}")
        if not args.commit:
            print("Dry run complete. Re-run with --commit to write custom.brand.")
            return
        commit(client)
    finally:
        client.close()


if __name__ == "__main__":
    main()
