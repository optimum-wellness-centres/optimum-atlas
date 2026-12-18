"""One-off script: builds the OMMC storefront navigation menu
via menuUpdate.

Collection links use type=COLLECTION with a resolved resourceId (resolved
live from the store's actual collections, not guessed). Page/blog links use
type=HTTP with the verified-live relative URL — the app's current Admin API
scopes don't include page/blog read access, so those aren't resource-typed;
verified instead via a live HTTP check against the public storefront before
this script was written. Group-heading items (denoted "#"
in the source spec) are non-navigating type=HTTP url="#" triggers.

Read-only by default: prints the built tree and requires --commit to
actually call menuUpdate.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from catalog_admin.local_settings import setting

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

MENU_HANDLE = setting("menu_handle")
MENU_TITLE = setting("menu_title")


def heading(title: str, children: list[dict]) -> dict:
    return {"title": title, "type": "HTTP", "url": "#", "items": children}


def link(title: str, path: str) -> dict:
    """Collection link — resourceId filled in later once handles are resolved."""
    return {"title": title, "type": "COLLECTION", "url": path, "items": []}


def http_link(title: str, path: str) -> dict:
    """Non-collection link (page/blog) — plain HTTP type, verified live."""
    return {"title": title, "type": "HTTP", "url": path, "items": []}


def build_tree() -> list[dict]:
    shop = heading("Shop", [
        heading("Featured", [
            link("Shop All", "/collections/shop-all-products"),
            link("Best Sellers", "/collections/best-sellers"),
            link("Winter Sale", "/collections/fall-sale"),
            link("The Essentials", "/collections/our-picks"),
        ]),
        heading("Shop by person", [
            link("Men", "/collections/men-1"),
            link("Women", "/collections/women"),
            link("Kids & Family", "/collections/kids-family"),
            link("Prenatal & Maternal", "/collections/prenatal-maternal"),
        ]),
        heading("Everyday wellness", [
            link("Skin & Body Care", "/collections/skin-body-care"),
            link("Bath, Body & Home", "/collections/bath-body-home"),
        ]),
    ])

    sleep = heading("Sleep", [
        heading("Shop Sleep", [
            link("Shop All Sleep", "/collections/sleep-relaxation"),
            link("Sleep Best Sellers", "/collections/sleep-best-sellers"),
            link("Sleep Bundles", "/collections/sleep-bundles"),
        ]),
        heading("Sleep by Concern", [
            link("Sleep Supplements", "/collections/sleep-supplements"),
            link("Stress & Relaxation", "/collections/stress-relaxation"),
            link("Magnesium", "/collections/magnesium"),
            link("Herbal Teas", "/collections/sleep-herbal-teas"),
            link("Aromatherapy & Topicals", "/collections/sleep-aromatherapy-topicals"),
            link("Pillows & Bedding", "/collections/pillows-bedding"),
        ]),
    ])

    nutrition = heading("Nutrition", [
        heading("Shop Nutrition", [
            link("Shop All Nutrition", "/collections/nutrition-vitality"),
            link("Nutrition Best Sellers", "/collections/nutrition-best-sellers"),
        ]),
        heading("Shop by goal", [
            link("Daily Foundations", "/collections/daily-foundations"),
            link("Brain, Focus & Mood", "/collections/brain-focus-mood"),
            link("Gut Health & Digestion", "/collections/gut-health-digestion"),
            link("Immune & Antioxidant Support", "/collections/immune-antioxidant-support"),
            link("Energy & Performance", "/collections/energy-performance"),
            link("Joint & Inflammation Support", "/collections/joint-inflammation-support"),
            link("Heart & Metabolic Health", "/collections/heart-metabolic-health"),
            link("Hormone & Reproductive Health", "/collections/hormone-reproductive-health"),
            link("Healthy Aging & Cellular Support", "/collections/healthy-aging-cellular-support"),
        ]),
        heading("Shop by type", [
            link("Multivitamins", "/collections/multivitamins"),
            link("Vitamins & Minerals", "/collections/vitamins-minerals"),
            link("Protein & Collagen", "/collections/protein-collagen"),
            link("Creatine & Sports Performance", "/collections/creatine-sports-performance"),
            link("Hydration & Electrolytes", "/collections/hydration-electrolytes"),
            link("Probiotics, Enzymes & Fiber", "/collections/probiotics-enzymes-fiber"),
            link("Functional Mushrooms", "/collections/functional-mushrooms"),
            link("Omega-3 & Fish Oil", "/collections/omega-3-fish-oil"),
            link("Amino Acids", "/collections/amino-acids"),
            link("Teas & Wellness Drinks", "/collections/teas-wellness-drinks"),
        ]),
    ])

    recovery = heading("Recovery", [
        heading("Shop Recovery", [
            link("Shop All Recovery", "/collections/relief-recovery"),
            link("Recovery Best Sellers", "/collections/recovery-best-sellers"),
            link("Recovery Bundles", "/collections/recovery-bundles"),
        ]),
        heading("Recovery by Concern", [
            link("Topical Pain Relief", "/collections/topical-pain-relief-pain-relief-recovery"),
            link("Hot & Cold Therapy", "/collections/hot-cold-therapy-pain-relief-recovery"),
            link("Massage & Myofascial Release", "/collections/massage-myofascial-release-pain-relief-recovery"),
            link("Braces & Supports", "/collections/braces-supports-pain-relief-recovery"),
            link("Mobility & Rehabilitation", "/collections/mobility-rehabilitation"),
            link("Posture & Ergonomics", "/collections/posture-ergonomics"),
            link("Red Light Therapy", "/collections/red-light-therapy"),
            link("Joint & Recovery Supplements", "/collections/joint-recovery-supplements"),
        ]),
    ])

    brands = heading("Brands", [
        heading("Supplement brands", [
            link("ATP Lab", "/collections/atp-lab"),
            link("Eversio Wellness", "/collections/eversio-wellness"),
            link("HD Muscle", "/collections/hd-muscle"),
            link("Metagenics", "/collections/metagenics"),
            link("NutraBio", "/collections/nutrabio"),
            link("XYMOGEN", "/collections/xymogen"),
            link("Younited Wellness", "/collections/younited-wellness"),
        ]),
        heading("Existing brands", [
            link("Essentials by Nature", "/collections/essentials-by-nature"),
            link("Greenhouse Juice Co.", "/collections/greenhouse-juice-co"),
            link("Honey Drops", "/collections/honey-drops"),
            link("Microjoy", "/collections/microjoy"),
            link("Mt. Angel Vitamins", "/collections/mt-angel-vitamins"),
            link("Tease Tea", "/collections/tease-tea"),
            link("Winged Women's Wellness", "/collections/winged-womens-wellness"),
            link("Woolzies", "/collections/woolzies"),
        ]),
    ])

    learn = heading("Learn", [
        http_link("About Us", "/pages/about-us"),
        http_link("Contact", "/pages/contact"),
        http_link("Blog", "/blogs/blog-posts"),
        http_link("FAQ", "/pages/faq"),
    ])

    clinic = heading("Clinic & Insurance", [
        link("All Clinic & Insurance Packages", "/collections/clinic-insurance-packages"),
        link("Chiropractic Packages", "/collections/chiropractic-packages"),
        link("Physiotherapy Packages", "/collections/physiotherapy-packages"),
    ])

    return [shop, sleep, nutrition, recovery, brands, learn, clinic]


def resolve_collection_ids(tree: list[dict], collections_by_handle: dict[str, dict]) -> list[str]:
    """Fills in resourceId for every COLLECTION-type item in place. Returns
    a list of handles that couldn't be resolved (should always be empty —
    checked live before this script was finalized).
    """
    missing: list[str] = []

    def walk(items: list[dict]) -> None:
        for item in items:
            if item["type"] == "COLLECTION":
                handle = item["url"].rsplit("/", 1)[-1]
                match = collections_by_handle.get(handle)
                if match is None:
                    missing.append(handle)
                else:
                    item["resourceId"] = match["id"]
            walk(item["items"])

    walk(tree)
    return missing


def strip_empty_items_key(tree: list[dict]) -> None:
    """menuUpdate wants leaf items to have items: [] explicitly (not absent),
    so this is a no-op placeholder kept for clarity — every node already
    carries 'items'. Left in case future edits add nodes without it.
    """
    def walk(items: list[dict]) -> None:
        for item in items:
            item.setdefault("items", [])
            walk(item["items"])

    walk(tree)


MENU_UPDATE_MUTATION = """
mutation UpdateNavMenu($id: ID!, $title: String!, $items: [MenuItemUpdateInput!]!) {
  menuUpdate(id: $id, title: $title, items: $items) {
    menu {
      id
      handle
      items {
        title type url
        items {
          title type url
          items { title type url }
        }
      }
    }
    userErrors { field message }
  }
}
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually call menuUpdate. Default is dry-run.")
    args = parser.parse_args()

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))

    # Resolve the menu's current ID by handle (menu() query only takes id,
    # not handle, so list and filter).
    menus_data = client.execute("query { menus(first: 50) { nodes { id handle } } }")
    match = next((m for m in menus_data["menus"]["nodes"] if m["handle"] == MENU_HANDLE), None)
    if match is None:
        print(f"No menu with handle {MENU_HANDLE!r} found — expected it to already exist.")
        client.close()
        sys.exit(1)
    menu_id = match["id"]

    collections_by_handle: dict[str, dict] = {}
    after = None
    while True:
        data = client.execute(
            "query($after: String) { collections(first: 250, after: $after) "
            "{ nodes { id handle } pageInfo { hasNextPage endCursor } } }",
            {"after": after},
        )
        conn = data["collections"]
        for n in conn["nodes"]:
            collections_by_handle[n["handle"]] = n
        if not conn["pageInfo"]["hasNextPage"]:
            break
        after = conn["pageInfo"]["endCursor"]

    tree = build_tree()
    missing = resolve_collection_ids(tree, collections_by_handle)
    strip_empty_items_key(tree)

    if missing:
        print(f"ABORTING: {len(missing)} collection handle(s) could not be resolved — not silently substituting:")
        for h in missing:
            print(" -", h)
        client.close()
        sys.exit(1)

    print(f"Menu {MENU_HANDLE!r} (id={menu_id}) — built tree with "
          f"{sum(1 for _ in _walk_count(tree))} total items.")

    if not args.commit:
        print("\nDry run (default). Re-run with --commit to write.")
        print(json.dumps(tree, indent=2)[:2000], "...")
        client.close()
        return

    result = client.execute(MENU_UPDATE_MUTATION, {"id": menu_id, "title": MENU_TITLE, "items": tree})
    payload = result["menuUpdate"]
    if payload["userErrors"]:
        print("userErrors:")
        for e in payload["userErrors"]:
            print(" -", e)
        client.close()
        sys.exit(1)

    print("menuUpdate succeeded.")
    print(json.dumps(payload["menu"], indent=2))
    client.close()


def _walk_count(items: list[dict]):
    for item in items:
        yield item
        yield from _walk_count(item["items"])


if __name__ == "__main__":
    main()
