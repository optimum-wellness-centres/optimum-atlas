"""Create and modernize the manual collections used by the storefront nav.

Dry-run by default. Pass ``--commit`` to write. Existing collections are
resolved by stable Shopify GID and their old title/handle are checked before
any mutation, so this cannot silently rename a different collection.
"""
from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.cli import _client
from catalog_admin.local_settings import shopify_id


@dataclass(frozen=True)
class Rename:
    collection_id: str
    old_title: str
    old_handle: str
    new_title: str
    new_handle: str
    description: str


@dataclass(frozen=True)
class Create:
    title: str
    handle: str
    description: str


RENAMES = (
    Rename(shopify_id("Collection", "navigation_collections_collection_01"), "Sleep & Self-Care", "shop-all-sleep-relaxation", "Sleep & Relaxation", "sleep-relaxation", "Sleep supplements, calming rituals, herbal teas, aromatherapy and bedding selected to support more restorative nights."),
    Rename(shopify_id("Collection", "navigation_collections_collection_02"), "Supplements & Nutrition", "shop-all-supplements-nutrition", "Nutrition & Vitality", "nutrition-vitality", "Evidence-informed supplements and nutrition for daily foundations, performance, digestion, cognition and long-term wellness."),
    Rename(shopify_id("Collection", "navigation_collections_collection_03"), "Pain Relief & Recovery", "shop-all-pain-relief-recovery", "Relief & Recovery", "relief-recovery", "Tools, topicals, supports, light therapy and targeted supplements for comfort, movement and recovery."),
    Rename(shopify_id("Collection", "navigation_collections_collection_04"), "Cognitive Health", "energy-focus", "Brain, Focus & Mood", "brain-focus-mood", "Nutritional support for memory, focus, mental clarity, mood and healthy brain function."),
    Rename(shopify_id("Collection", "navigation_collections_collection_05"), "Immunity Support & General Wellness", "immunity-general-wellness-supplements-nutrition", "Immune & Antioxidant Support", "immune-antioxidant-support", "Vitamins, botanicals and antioxidants that support immune function and cellular protection."),
    Rename(shopify_id("Collection", "navigation_collections_collection_06"), "Relaxation & Sleep Support", "relaxation-sleep-support-supplements-nutrition", "Stress & Relaxation", "stress-relaxation", "Adaptogens, amino acids, minerals and calming formulas for stress resilience and relaxation."),
    Rename(shopify_id("Collection", "navigation_collections_collection_07"), "Strength & Rehabilitation", "strength-rehabilitation-pain-relief-recovery", "Mobility & Rehabilitation", "mobility-rehabilitation", "Movement, strengthening and rehabilitation tools for mobility, stability and an active recovery plan."),
    Rename(shopify_id("Collection", "navigation_collections_collection_08"), "Posture & Spinal Support", "posture-spinal-support-pain-relief-recovery", "Posture & Ergonomics", "posture-ergonomics", "Pillows, supports and posture tools designed for more comfortable positioning at rest and in motion."),
    Rename(shopify_id("Collection", "navigation_collections_collection_09"), "Sleep Aids & Supplements", "sleep-aids-supplements-sleep-relaxation", "Sleep Supplements", "sleep-supplements", "Magnesium, amino acids, botanicals and targeted formulas selected to support relaxation and restful sleep."),
    Rename(shopify_id("Collection", "navigation_collections_collection_10"), "Aromatherapy for Sleep", "aromatherapy-for-sleep-sleep-relaxation", "Aromatherapy & Topicals", "sleep-aromatherapy-topicals", "Aromatherapy and topical rituals for winding down, relaxation and nighttime self-care."),
    Rename(shopify_id("Collection", "navigation_collections_collection_11"), "Herbal Teas for Sleep", "herbal-teas-for-sleep-sleep-relaxation", "Herbal Teas", "sleep-herbal-teas", "Caffeine-conscious herbal tea blends for calm evenings and comforting daily rituals."),
    Rename(shopify_id("Collection", "navigation_collections_collection_12"), "Sleep Comfort & Bedding", "sleep-comfort-bedding-sleep-relaxation", "Pillows & Bedding", "pillows-bedding", "Pillows, sheets and sleep-surface essentials selected for comfort and restorative rest."),
    Rename(shopify_id("Collection", "navigation_collections_collection_13"), "Women's Health & Maternity", "womens-health-maternity-supplements-nutrition", "Hormone & Reproductive Health", "hormone-reproductive-health", "Nutritional support for hormone balance, reproductive health, menopause and life-stage needs."),
    Rename(shopify_id("Collection", "navigation_collections_collection_14"), "Skin Health", "beauty-skin-health-supplements-nutrition", "Skin & Body Care", "skin-body-care", "Topical care and nutritional support for healthy-looking skin and everyday body care."),
    Rename(shopify_id("Collection", "navigation_collections_collection_15"), "Packages", "packages", "Bundles", "bundles", "Curated product combinations built around sleep, recovery and everyday wellness routines."),
    Rename(shopify_id("Collection", "navigation_collections_collection_16"), "Children", "children", "Kids & Family", "kids-family", "Wellness and recovery products selected for family and age-appropriate routines."),
    Rename(shopify_id("Collection", "navigation_collections_collection_17"), "Bath & Body", "bath-body", "Bath, Body & Home", "bath-body-home", "Low-waste bath, body, hair-care and home essentials for everyday routines."),
    Rename(shopify_id("Collection", "navigation_collections_collection_18"), "Bestsellers", "bestsellers", "Best Sellers", "best-sellers", "Customer favourites across sleep, nutrition and recovery."),
    Rename(shopify_id("Collection", "navigation_collections_collection_19"), "Bestsellers - Nutrition & Vitality", "bestsellers-nutrition-vitality", "Nutrition Best Sellers", "nutrition-best-sellers", "Popular nutrition and supplement picks from across the store."),
    Rename(shopify_id("Collection", "navigation_collections_collection_20"), "Bestsellers - Relief & Recovery", "bestsellers-relief-recovery", "Recovery Best Sellers", "recovery-best-sellers", "Popular recovery tools, topicals and supports."),
    Rename(shopify_id("Collection", "navigation_collections_collection_21"), "Bestsellers - Sleep & Self-Care", "bestsellers-sleep-relaxation", "Sleep Best Sellers", "sleep-best-sellers", "Popular sleep, relaxation and nighttime-comfort picks."),
    Rename(shopify_id("Collection", "navigation_collections_collection_22"), "MVA & WCB Packages", "mva-wcb-packages-pain-relief-recovery", "Clinic & Insurance Packages", "clinic-insurance-packages", "Clinic-directed MVA and WCB packages for physiotherapy and chiropractic care plans."),
    Rename(shopify_id("Collection", "navigation_collections_collection_23"), "Chiropractic (MVA & WCB Packages)", "chiropractic-mva-wcb-packages", "Chiropractic Packages", "chiropractic-packages", "Clinic-directed MVA and WCB packages for chiropractic care plans."),
    Rename(shopify_id("Collection", "navigation_collections_collection_24"), "Physiotherapy (MVA & WCB Packages)", "physiotherapy-mva-wcb-packages", "Physiotherapy Packages", "physiotherapy-packages", "Clinic-directed MVA and WCB packages for physiotherapy care plans."),
    Rename(shopify_id("Collection", "navigation_collections_collection_25"), "Energy & Vitality", "cognitive-health", "Energy & Performance", "energy-performance", "Nutrition for daily energy, hydration, training performance, stamina and recovery."),
)


CREATES = (
    Create("Daily Foundations", "daily-foundations", "Multivitamins, core nutrients, greens and daily wellness formulas that help establish a strong nutritional baseline."),
    Create("Gut Health & Digestion", "gut-health-digestion", "Probiotics, enzymes, fibre and targeted formulas for digestion, intestinal health and the microbiome."),
    Create("Joint & Inflammation Support", "joint-inflammation-support", "Nutritional support for joint comfort, cartilage, mobility and a healthy inflammatory response."),
    Create("Heart & Metabolic Health", "heart-metabolic-health", "Support for cardiovascular wellness, healthy glucose metabolism, lipids and metabolic function."),
    Create("Healthy Aging & Cellular Support", "healthy-aging-cellular-support", "Antioxidants and targeted nutrients for cellular health, mitochondrial function and healthy aging."),
    Create("Multivitamins", "multivitamins", "Broad-spectrum multivitamin and mineral formulas for daily nutritional coverage and specific life stages."),
    Create("Vitamins & Minerals", "vitamins-minerals", "Individual vitamins, minerals and focused micronutrient formulas."),
    Create("Protein & Collagen", "protein-collagen", "Protein powders, collagen, bars and nutritional shakes for active living and daily nutrition."),
    Create("Creatine & Sports Performance", "creatine-sports-performance", "Creatine, pre-workout, intra-workout and performance nutrition for training, strength and recovery."),
    Create("Hydration & Electrolytes", "hydration-electrolytes", "Electrolytes and hydration formulas for everyday fluid balance, activity and recovery."),
    Create("Probiotics, Enzymes & Fiber", "probiotics-enzymes-fiber", "Probiotics, digestive enzymes, prebiotics and fibre for digestive and microbiome support."),
    Create("Functional Mushrooms", "functional-mushrooms", "Lion's mane, reishi, cordyceps, chaga, turkey tail, maitake and multi-mushroom extracts."),
    Create("Omega-3 & Fish Oil", "omega-3-fish-oil", "EPA, DHA and specialty lipid formulas for heart, brain, joint and general wellness."),
    Create("Amino Acids", "amino-acids", "Individual and blended amino acids for performance, relaxation, recovery and targeted nutritional support."),
    Create("Teas & Wellness Drinks", "teas-wellness-drinks", "Herbal teas, wellness shots and functional drink mixes for convenient daily routines."),
    Create("Magnesium", "magnesium", "Oral and topical magnesium products for mineral support, muscle function and relaxation."),
    Create("Sleep Bundles", "sleep-bundles", "Curated combinations of sleep, relaxation and nighttime-comfort products."),
    Create("Recovery Bundles", "recovery-bundles", "Curated recovery combinations for comfort, mobility and at-home rehabilitation."),
    Create("Joint & Recovery Supplements", "joint-recovery-supplements", "Ingestible support for joints, connective tissue, exercise recovery and a healthy inflammatory response."),
    Create("Prenatal & Maternal", "prenatal-maternal", "Prenatal nutrition and comforting products selected for pregnancy and maternal wellness routines."),
)


QUERY = """
query NavigationCollections($after: String) {
  collections(first: 100, after: $after) {
    edges { node { id title handle descriptionHtml ruleSet { appliedDisjunctively } } }
    pageInfo { hasNextPage endCursor }
  }
}
"""

UPDATE = """
mutation UpdateNavigationCollection($collection: CollectionUpdateInput!) {
  collectionUpdate(collection: $collection) {
    collection { id title handle descriptionHtml }
    userErrors { field message }
  }
}
"""

CREATE = """
mutation CreateNavigationCollection($collection: CollectionCreateInput!) {
  collectionCreate(collection: $collection) {
    collection { id title handle descriptionHtml }
    userErrors { field message }
  }
}
"""


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    with _client() as client:
        nodes = list(client.paginate(QUERY, {}, ("collections",)))
        by_id = {node["id"]: node for node in nodes}
        by_title = {node["title"]: node for node in nodes}
        by_handle = {node["handle"]: node for node in nodes}

        actions: list[dict[str, object]] = []
        for rename in RENAMES:
            live = by_id.get(rename.collection_id)
            if live is None:
                raise SystemExit(f"Collection {rename.collection_id} no longer exists")
            valid_old = live["title"] == rename.old_title and live["handle"] == rename.old_handle
            valid_new = live["title"] == rename.new_title and live["handle"] == rename.new_handle
            if not valid_old and not valid_new:
                raise SystemExit(
                    f"Refusing to rename {rename.collection_id}: live title/handle is "
                    f"{live['title']!r}/{live['handle']!r}"
                )
            if live.get("ruleSet") is not None:
                raise SystemExit(f"Refusing to modify smart collection {live['title']!r}")
            if valid_old or live.get("descriptionHtml", "") != rename.description:
                actions.append({"kind": "rename", "spec": rename, "before": live})

        for create in CREATES:
            title_match = by_title.get(create.title)
            handle_match = by_handle.get(create.handle)
            if title_match and title_match.get("ruleSet") is not None:
                raise SystemExit(f"Existing {create.title!r} collection is not manual")
            if title_match and title_match["handle"] != create.handle:
                raise SystemExit(f"Existing {create.title!r} has unexpected handle {title_match['handle']!r}")
            if handle_match and handle_match["title"] != create.title:
                raise SystemExit(f"Handle {create.handle!r} belongs to {handle_match['title']!r}")
            if not title_match:
                actions.append({"kind": "create", "spec": create})

        print(f"{len(actions)} collection action(s) proposed")
        for action in actions:
            spec = action["spec"]
            if action["kind"] == "rename":
                print(f"  RENAME {spec.old_title} -> {spec.new_title} ({spec.new_handle})")
            else:
                print(f"  CREATE {spec.title} ({spec.handle})")

        if not args.commit:
            print("Dry run only; pass --commit to write.")
            return

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        run_dir = Path("runs") / f"navigation_collections_{timestamp}"
        run_dir.mkdir(parents=True, exist_ok=False)
        backup = {
            "created_at": timestamp,
            "renames": [action["before"] for action in actions if action["kind"] == "rename"],
            "creates": [],
        }
        (run_dir / "backup.json").write_text(json.dumps(backup, indent=2), encoding="utf-8")

        results: list[dict[str, object]] = []
        for action in actions:
            spec = action["spec"]
            if action["kind"] == "rename":
                payload = client.execute(
                    UPDATE,
                    {
                        "collection": {
                            "id": spec.collection_id,
                            "title": spec.new_title,
                            "handle": spec.new_handle,
                            "redirectNewHandle": True,
                            "descriptionHtml": f"<p>{spec.description}</p>",
                        }
                    },
                )["collectionUpdate"]
            else:
                payload = client.execute(
                    CREATE,
                    {
                        "collection": {
                            "title": spec.title,
                            "handle": spec.handle,
                            "descriptionHtml": f"<p>{spec.description}</p>",
                        }
                    },
                )["collectionCreate"]
            if payload["userErrors"]:
                raise SystemExit(f"Shopify rejected {action['kind']} {spec}: {payload['userErrors']}")
            results.append({"kind": action["kind"], "collection": payload["collection"]})
            if action["kind"] == "create":
                backup["creates"].append(payload["collection"])
                (run_dir / "backup.json").write_text(json.dumps(backup, indent=2), encoding="utf-8")

        (run_dir / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
        print(f"Completed {len(results)} collection action(s). Backup: {run_dir / 'backup.json'}")


if __name__ == "__main__":
    main()
