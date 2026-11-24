"""Assign the existing HD Muscle brand metaobject to the 2026-08-25 imports.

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


BRAND_METAOBJECT_ID = shopify_id("Metaobject", "hd_muscle_brand_metaobject_01")
PRODUCT_IDS = (
    shopify_id("Product", "hd_muscle_updates_product_01"),
    shopify_id("Product", "hd_muscle_updates_product_02"),
    shopify_id("Product", "hd_muscle_updates_product_03"),
    shopify_id("Product", "hd_muscle_updates_product_04"),
    shopify_id("Product", "hd_muscle_updates_product_05"),
    shopify_id("Product", "hd_muscle_updates_product_06"),
    shopify_id("Product", "hd_muscle_updates_product_07"),
    shopify_id("Product", "hd_muscle_updates_product_08"),
    shopify_id("Product", "hd_muscle_updates_product_09"),
    shopify_id("Product", "hd_muscle_updates_product_10"),
    shopify_id("Product", "hd_muscle_updates_product_11"),
)
BACKUP_DIR = Path(__file__).parent / "output" / "backups"

PRODUCT_QUERY = """
query HDMuscleProductBrand($id: ID!) {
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

SET_MUTATION = """
mutation HDMuscleSetBrand($metafields: [MetafieldsSetInput!]!) {
  metafieldsSet(metafields: $metafields) {
    metafields { id namespace key value }
    userErrors { field message code }
  }
}
"""

DELETE_MUTATION = """
mutation HDMuscleDeleteBrand($metafields: [MetafieldIdentifierInput!]!) {
  metafieldsDelete(metafields: $metafields) {
    deletedMetafields { ownerId namespace key }
    userErrors { field message }
  }
}
"""


def fetch_products(client: ShopifyClient, product_ids: tuple[str, ...]) -> list[dict]:
    products = []
    for product_id in product_ids:
        product = client.execute(PRODUCT_QUERY, {"id": product_id})["product"]
        if product is None:
            raise RuntimeError(f"Shopify product not found: {product_id}")
        products.append(product)
    return products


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
    products = fetch_products(client, PRODUCT_IDS)
    backup = {
        "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "brand_metaobject_id": BRAND_METAOBJECT_ID,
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
    backup_path = BACKUP_DIR / f"hd_muscle_brand_{stamp}.json"
    backup_path.write_text(json.dumps(backup, indent=2) + "\n", encoding="utf-8")

    values = [
        {
            "ownerId": product["id"],
            "namespace": "custom",
            "key": "brand",
            "type": "metaobject_reference",
            "value": BRAND_METAOBJECT_ID,
        }
        for product in products
        if not product["metafield"] or product["metafield"]["value"] != BRAND_METAOBJECT_ID
    ]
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
        products = fetch_products(client, PRODUCT_IDS)
        for product in products:
            current = product["metafield"]["reference"]["displayName"] if product["metafield"] else "(empty)"
            print(f"{product['title']}: {current} -> HD Muscle")
        if not args.commit:
            print("Dry run complete. Re-run with --commit to write custom.brand.")
            return
        commit(client)
    finally:
        client.close()


if __name__ == "__main__":
    main()
