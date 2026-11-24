"""Create CanPrev products with verified regulatory information.

Preview the productSet payloads by default. Use --commit to create products.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from catalog_admin.local_settings import setting, shopify_id

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

VENDOR = "Optimum Mind & Movement Collective"
CANPREV_BRAND_METAOBJECT_ID = shopify_id("Metaobject", "canprev_products_metaobject_01")

with open(Path(__file__).parent / "output" / "canprev_regulatory_20260824.json", encoding="utf-8") as f:
    REG = json.load(f)

PRODUCTS = [
    {
        "title": "CanPrev Prime Fertility Powder (formerly Prime Cycle) - Wild Berry Lemonade 291g",
        "description_bullet": "Supports fertility, healthy ovulation, and egg quality",
        "description_paragraph": (
            "A comprehensive fertility-support powder combining myo-inositol, choline, "
            "N-acetyl-cysteine, CoQ10, L-5-methyltetrahydrofolate, chromium, and L-arginine. "
            "Helps reduce the risk of neural tube defects when taken daily starting at least "
            "three months before conception and continuing through early pregnancy, and may "
            "help manage symptoms of polycystic ovarian syndrome (PCOS), including restoring "
            "normal ovulation, reducing serum testosterone, and supporting healthy glucose "
            "metabolism."
        ),
        "price": setting("canprev_price_01"),
        "reg_key": "Prime Fertility Powder",
    },
    {
        "title": "CanPrev Collagen Full Spectrum Peptiplus Powder 250g",
        "description_bullet": "Hydrolyzed collagen peptides for joint and connective tissue support",
        "description_paragraph": (
            "Each scoop provides 5 g of Peptiplus hydrolyzed bovine collagen, a source of the "
            "essential amino acid lysine involved in collagen formation. Helps reduce joint "
            "pain associated with osteoarthritis. Unflavoured and easily mixed into hot or "
            "cold beverages."
        ),
        "price": setting("canprev_price_02"),
        "reg_key": "Collagen Full Spectrum Peptiplus",
    },
    {
        "title": "CanPrev Vitamin C 1000mg 240 v-caps",
        "description_bullet": "High-potency vitamin C for immune and connective tissue support",
        "description_paragraph": (
            "A factor in the maintenance of good health and an antioxidant that helps the "
            "body metabolize fats and protein. Supports the development and maintenance of "
            "bones, cartilage, teeth, and gums, helps in wound healing and connective tissue "
            "formation, and helps prevent vitamin C deficiency."
        ),
        "price": setting("canprev_price_03"),
        "reg_key": "Vitamin C 1000mg",
    },
    {
        "title": "CanPrev D3 & K2 Drops 15mL",
        "description_bullet": "Liquid vitamin D3 + K2 (MK-7) for bone and immune support",
        "description_paragraph": (
            "An easy-to-dose liquid combining vitamin D3 (cholecalciferol) and vitamin K2 "
            "(menaquinone-7) in an MCT oil base. Helps in the absorption and use of calcium "
            "and phosphorus, supports the development and maintenance of strong bones and "
            "teeth, and helps maintain immune function. Vitamin D intake, combined with "
            "sufficient calcium, a healthy diet, and regular exercise, may reduce the risk of "
            "developing osteoporosis."
        ),
        "price": setting("canprev_price_04"),
        "reg_key": "D3 & K2 Drops",
    },
    {
        "title": "CanPrev Magnesium Full Spectrum 120 v-caps",
        "description_bullet": "Four-form magnesium complex for muscle, bone, and energy support",
        "description_paragraph": (
            "Combines magnesium aspartate, bisglycinate, L-threonate, and malate for "
            "broad-spectrum support. Helps maintain normal muscle function, including the "
            "heart muscle, supports bone development and energy metabolism, and helps "
            "maintain normal electrolyte balance."
        ),
        "price": setting("canprev_price_05"),
        "reg_key": "Magnesium Full Spectrum",
    },
]

PRODUCT_SET_MUTATION = """
mutation CreateProduct($input: ProductSetInput!) {
  productSet(input: $input, synchronous: true) {
    product {
      id
      title
      handle
      variants(first: 1) { nodes { id price } }
    }
    userErrors { field message }
  }
}
"""


def build_description_html(bullet: str, paragraph: str) -> str:
    return f"<ul>\n<li>{bullet}</li>\n</ul>\n\n<p>{paragraph}</p>\n"


def build_metafields(reg: dict) -> list[dict]:
    fields = [
        {"namespace": "custom", "key": "brand", "type": "metaobject_reference", "value": CANPREV_BRAND_METAOBJECT_ID},
        {"namespace": "supplement", "key": "npn", "type": "single_line_text_field", "value": reg["npn"]},
        {"namespace": "supplement", "key": "recommended_use", "type": "multi_line_text_field", "value": reg["use"]},
        {"namespace": "supplement", "key": "medicinal_ingredients", "type": "multi_line_text_field", "value": reg["medicinal"]},
        {"namespace": "supplement", "key": "recommended_dose", "type": "multi_line_text_field", "value": reg["dose"]},
        {"namespace": "compliance", "key": "regulatory_status", "type": "single_line_text_field", "value": "Verified - Health Canada"},
        {"namespace": "compliance", "key": "regulatory_source", "type": "url", "value": reg["source_url"]},
        {"namespace": "compliance", "key": "last_verified", "type": "date", "value": "2026-08-24"},
    ]
    if reg.get("non_medicinal"):
        fields.append({"namespace": "supplement", "key": "non_medicinal_ingredients", "type": "multi_line_text_field", "value": reg["non_medicinal"]})
    if reg.get("cautions"):
        fields.append({"namespace": "supplement", "key": "cautions_warnings", "type": "multi_line_text_field", "value": reg["cautions"]})
    return fields


def build_payload(p: dict) -> dict:
    reg = REG[p["reg_key"]]
    return {
        "title": p["title"],
        "vendor": VENDOR,
        "status": "ACTIVE",
        "descriptionHtml": build_description_html(p["description_bullet"], p["description_paragraph"]),
        "productOptions": [{"name": "Title", "values": [{"name": "Default Title"}]}],
        "metafields": build_metafields(reg),
        "variants": [
            {
                "optionValues": [{"optionName": "Title", "name": "Default Title"}],
                "price": p["price"],
            }
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually create the products. Default is dry-run.")
    args = parser.parse_args()

    print(f"{len(PRODUCTS)} product(s) to create:\n")
    payloads = []
    for p in PRODUCTS:
        payload = build_payload(p)
        payloads.append(payload)
        reg = REG[p["reg_key"]]
        print(f"=== {p['title']} ===")
        print(f"  Vendor: {VENDOR}  |  Brand tag: CanPrev  |  Status: ACTIVE")
        print(f"  Price: ${p['price']} CAD")
        print(f"  NPN: {reg['npn']} ({reg['hc_name']})")
        print(f"  Description: {p['description_bullet']}")
        print(f"    {p['description_paragraph'][:120]}...")
        print()

    if not args.commit:
        print("Dry run complete. Re-run with --commit to create these products.")
        return

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    created = []
    for p, payload in zip(PRODUCTS, payloads):
        result = client.execute(PRODUCT_SET_MUTATION, {"input": payload})
        errors = result["productSet"]["userErrors"]
        if errors:
            print(f"  FAILED: {p['title']} -> {errors}")
            continue
        product = result["productSet"]["product"]
        created.append(product)
        print(f"  created: {product['title']} -> {product['id']} (handle: {product['handle']})")

    client.close()
    print(f"\n{len(created)} of {len(PRODUCTS)} product(s) created.")


if __name__ == "__main__":
    main()
