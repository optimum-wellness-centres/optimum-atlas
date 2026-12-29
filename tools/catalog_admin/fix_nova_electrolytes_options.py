"""One-time guarded translation of Nova Pharma Electrolytes variant options."""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient
from catalog_admin.local_settings import shopify_id


PRODUCT_ID = shopify_id("Product", "french_metafield_translations_product_11")
OUTPUT_DIR = Path(__file__).resolve().parent / "output"

EXPECTED = {
    shopify_id("ProductOption", "nova_electrolytes_options_product_option_01"): {
        "name": "Saveur",
        "new_name": "Flavour",
        "values": {
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_01"): ("Barbotine à la framboise", "Raspberry Slush"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_02"): ("Bleu givré", "Blue Freeze"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_03"): ("Fraise et rhubarbe", "Strawberry Rhubarb"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_04"): ("Limonade", "Lemonade"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_05"): ("Pêche", "Peach"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_06"): ("Punch aux fruits", "Fruit Punch"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_07"): ("Sorbet agrumes", "Citrus Sorbet"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_08"): ("Tangerine et baies", "Tangerine & Berries"),
        },
    },
    shopify_id("ProductOption", "nova_electrolytes_options_product_option_02"): {
        "name": "Format",
        "new_name": "Size",
        "values": {
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_09"): ("25 portions", "25 Servings"),
            shopify_id("ProductOptionValue", "nova_electrolytes_options_product_option_value_10"): ("20 portions individuelles", "20 Single Servings"),
        },
    },
}

QUERY = """
query NovaElectrolytes($id: ID!) {
  product(id: $id) {
    id title handle vendor status updatedAt
    options {
      id name position
      optionValues { id name hasVariants }
    }
    variants(first: 100) {
      nodes {
        id title sku barcode
        selectedOptions { name value }
        deliveryProfile { id name }
      }
    }
  }
}
"""

MUTATION = """
mutation UpdateOption(
  $productId: ID!
  $option: OptionUpdateInput!
  $values: [OptionValueUpdateInput!]
) {
  productOptionUpdate(
    productId: $productId
    option: $option
    optionValuesToUpdate: $values
    variantStrategy: LEAVE_AS_IS
  ) {
    product {
      id updatedAt
      options { id name position optionValues { id name hasVariants } }
      variants(first: 100) {
        nodes {
          id title sku barcode
          selectedOptions { name value }
          deliveryProfile { id name }
        }
      }
    }
    userErrors { field message code }
  }
}
"""


def assert_expected(product: dict) -> None:
    if product["id"] != PRODUCT_ID or product["title"] != "Electrolytes":
        raise RuntimeError("Product identity guard failed")
    live_options = {option["id"]: option for option in product["options"]}
    if set(live_options) != set(EXPECTED):
        raise RuntimeError("Option IDs changed; refusing to write")
    for option_id, spec in EXPECTED.items():
        live = live_options[option_id]
        if live["name"] != spec["name"]:
            raise RuntimeError(
                f"Option {option_id} expected {spec['name']!r}, found {live['name']!r}"
            )
        live_values = {value["id"]: value["name"] for value in live["optionValues"]}
        expected_values = {
            value_id: names[0] for value_id, names in spec["values"].items()
        }
        if live_values != expected_values:
            raise RuntimeError(
                f"Option values changed for {live['name']}; refusing to write"
            )


def variant_identity(product: dict) -> list[dict]:
    return sorted(
        [
            {
                "id": variant["id"],
                "sku": variant["sku"],
                "barcode": variant["barcode"],
                "delivery_profile": variant["deliveryProfile"],
            }
            for variant in product["variants"]["nodes"]
        ],
        key=lambda row: row["id"],
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()
    config = load_config()
    with ShopifyClient(config, TokenManager(config)) as client:
        before = client.execute(QUERY, {"id": PRODUCT_ID})["product"]
        assert_expected(before)
        if not args.commit:
            print("Product, options and values match. Use --commit to apply the translations.")
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup_path = OUTPUT_DIR / "backups" / f"nova_electrolytes_options_{stamp}.json"
        backup_path.parent.mkdir(parents=True, exist_ok=True)
        backup_path.write_text(
            json.dumps(before, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        for option_id, spec in EXPECTED.items():
            result = client.execute(
                MUTATION,
                {
                    "productId": PRODUCT_ID,
                    "option": {
                        "id": option_id,
                        "name": spec["new_name"],
                    },
                    "values": [
                        {"id": value_id, "name": names[1]}
                        for value_id, names in spec["values"].items()
                    ],
                },
            )["productOptionUpdate"]
            if result["userErrors"]:
                raise RuntimeError(
                    f"Failed updating {spec['name']}: {result['userErrors']}"
                )

        after = client.execute(QUERY, {"id": PRODUCT_ID})["product"]
        if variant_identity(before) != variant_identity(after):
            raise RuntimeError("Variant IDs, SKUs, barcodes, or delivery profiles changed")
        expected_after = {
            spec["new_name"]: [names[1] for names in spec["values"].values()]
            for spec in EXPECTED.values()
        }
        actual_after = {
            option["name"]: [value["name"] for value in option["optionValues"]]
            for option in after["options"]
        }
        if actual_after != expected_after:
            raise RuntimeError(
                f"Post-write option verification failed: {actual_after!r}"
            )

        print(
            json.dumps(
                {
                    "product": {key: after[key] for key in ("id", "title", "handle", "vendor")},
                    "backup": str(backup_path),
                    "options": actual_after,
                    "variants_verified_unchanged": len(after["variants"]["nodes"]),
                    "delivery_profile": after["variants"]["nodes"][0]["deliveryProfile"],
                },
                indent=2,
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
