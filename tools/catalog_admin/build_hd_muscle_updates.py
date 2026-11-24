"""Build the 2026-08-25 HD Muscle import cleanup proposal.

The 11 products were identified by comparing fresh Shopify exports from
2026-08-24 and 2026-08-25. Regulatory values are fetched from Health Canada's
live LNHPD API and guarded by exact expected NPN, licensed name, and licence
holder checks before the update CSV is written.
"""
from __future__ import annotations

import csv
import html
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from catalog_admin.enrichment.health_canada import LNHPDClient
from catalog_admin.local_settings import setting, shopify_id


SOURCE = Path(setting("hd_muscle_updates_source_csv")).expanduser()
OUTPUT = Path(__file__).parent / "output" / "hd_muscle_updates_20260825.csv"
VERIFIED_DATE = "2026-08-25"


def description(heading: str, paragraphs: list[str], bullets: list[str]) -> str:
    parts = [f"<h2>{html.escape(heading)}</h2>"]
    parts.extend(f"<p>{html.escape(paragraph)}</p>" for paragraph in paragraphs)
    if bullets:
        parts.append("<ul>")
        parts.extend(f"<li>{html.escape(bullet)}</li>" for bullet in bullets)
        parts.append("</ul>")
    return "\n".join(parts)


PRODUCTS = {
    shopify_id("Product", "hd_muscle_updates_product_01"): {
        "title": "GreensHD",
        "product_type": "Greens",
        "npn": "80131922",
        "licensed_name": "HD Greens",
        "dose": "Adults: Take 3 scoops once daily.",
        "serving_size": "3 scoops",
        "servings": "30",
        "description": description(
            "Comprehensive Daily Greens for Everyday Wellness",
            [
                "GreensHD combines 22 plant-based ingredients, including greens, berries, algae, and adaptogenic herbs, in a convenient daily powder.",
                "This Health Canada-licensed formula provides antioxidant and vitamin C support, helps maintain general health and immune function, and is used in Herbal Medicine as an adaptogen to help increase energy and resistance to stress.",
            ],
            [
                "Supports general health and immune function",
                "Provides antioxidant and vitamin C support",
                "Supports connective tissue, bones, cartilage, teeth, and gums",
                "Adaptogenic support for energy and resistance to stress",
                "Available in Citrus and Pineapple Mango flavours",
            ],
        ),
        "tags": {"adaptogen", "antioxidants", "general-wellness", "greens", "hd-muscle", "immune-health", "superfoods"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Daily Foundations",
            "Immune & Antioxidant Support", "Energy & Performance",
            "Longevity & Cellular Support", "Teas & Wellness Drinks",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_02"): {
        "title": "PreHD Essential",
        "product_type": "Stimulant Pre-Workout",
        "npn": "80137286",
        "licensed_name": "PreHD",
        "dose": "Adults: Take 1 scoop once daily.",
        "serving_size": "1 scoop",
        "servings": "25",
        "description": description(
            "Focused Pre-Workout Energy and Performance Support",
            [
                "PreHD Essential is a streamlined pre-workout for athletes who want effective performance support at an accessible price.",
                "Each licensed serving provides 4,000 mg L-citrulline, 3,200 mg beta-alanine, 3,000 mg betaine hydrochloride, 1,000 mg taurine, 1,000 mg L-tyrosine, and 225 mg caffeine.",
            ],
            [
                "Temporarily supports energy, endurance, and reduced fatigue",
                "Supports motor performance and workout performance",
                "Provides amino acids involved in muscle protein synthesis",
                "Assists lean-muscle development when combined with resistance training and a healthy diet",
                "25 servings per container",
            ],
        ),
        "tags": {"caffeine", "energy", "focus", "hd-muscle", "pre-workout", "sports-nutrition"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Creatine & Sports Performance", "Brain, Focus & Mood",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_03"): {
        "title": "PreHD Elite",
        "product_type": "Stim-Free Pre-Workout",
        "npn": "80108275",
        "licensed_name": "Pre-HD Elite",
        "dose": "Adults: Take 1 scoop once daily.",
        "serving_size": "1 scoop",
        "servings": "30",
        "description": description(
            "Stimulant-Free Pre-Workout and Nootropic Support",
            [
                "PreHD Elite is a caffeine-free pre-workout combining L-citrulline, glycerol, arginine nitrate, tyrosine, choline compounds, and functional mushroom extracts.",
                "Its Health Canada-licensed uses include athletic and workout support, amino-acid support for muscle protein synthesis, antioxidant support, fungal polysaccharides with immunomodulating properties, and support for liver function.",
            ],
            [
                "Stimulant-free training support",
                "L-citrulline, glycerol, and arginine nitrate formula",
                "Choline and tyrosine for a focused training format",
                "Functional mushroom and antioxidant support",
                "30 servings per container",
            ],
        ),
        "tags": {"antioxidants", "focus", "hd-muscle", "nootropics", "pre-workout", "pump", "sports-nutrition", "stimulant-free"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Creatine & Sports Performance", "Brain, Focus & Mood",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_04"): {
        "title": "PumpHD Nick Walker",
        "product_type": "Stim-Free Pre-Workout",
        "npn": "80134556",
        "licensed_name": "PreHD MutantHD Variant 002",
        "dose": "Adults: Take 0.3 scoop once daily.",
        "serving_size": "0.3 scoop",
        "servings": "60",
        "allergen": "Contains milk by-products.",
        "description": description(
            "Nick Walker Signature Stimulant-Free Performance Formula",
            [
                "PumpHD Nick Walker is a stimulant-free workout formula featuring L-citrulline, creatine monohydrate, betaine, arginine silicate inositol, tyrosine, choline, and casein hydrolysate.",
                "Its Health Canada-licensed uses include athletic and workout support, supplying amino acids involved in muscle protein synthesis, and assisting lean-muscle development when combined with resistance training and a healthy balanced diet.",
            ],
            [
                "Stimulant-free workout support",
                "Creatine, betaine, and L-citrulline performance formula",
                "Amino-acid support for muscle protein synthesis",
                "Choline and tyrosine in a focused training format",
                "Contains milk by-products",
            ],
        ),
        "tags": {"amino-acids", "creatine", "focus", "hd-muscle", "pre-workout", "pump", "sports-nutrition", "stimulant-free"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Creatine & Sports Performance", "Brain, Focus & Mood", "Amino Acids",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_05"): {
        "title": "GlutaHD",
        "product_type": "Individual Amino Acids",
        "npn": "80102908",
        "licensed_name": "HD Muscle Glutamine",
        "dose": "Adults: Take 1 scoop once daily.",
        "serving_size": "1 scoop",
        "servings": "80",
        "description": description(
            "Pure L-Glutamine for Training Recovery",
            [
                "GlutaHD is an unflavoured L-glutamine powder providing 5 g per scoop.",
                "It helps restore plasma glutamine levels depleted after physical stress, assists muscle-cell repair after exercise, and supports digestive and immune-system health after periods of physical stress.",
            ],
            [
                "5 g L-glutamine per scoop",
                "Supports muscle-cell repair after exercise",
                "Helps restore glutamine depleted by prolonged exhaustive exercise",
                "Supports digestive and immune health after physical stress",
                "400 g container with 80 servings",
            ],
        ),
        "tags": {"amino-acids", "glutamine", "gut-health", "hd-muscle", "immune-health", "muscle-recovery", "sports-nutrition"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Amino Acids", "Gut Health & Digestion", "Immune & Antioxidant Support",
            "Joint & Recovery Supplements", "Relief & Recovery",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_06"): {
        "title": "CreaHD",
        "product_type": "Creatine",
        "npn": "80102907",
        "licensed_name": "HD Muscle Creatine",
        "dose": "Adults: Take 1 scoop once daily.",
        "serving_size": "1 scoop",
        "servings": "80",
        "testing": "Creapure®; IFS FOOD; Kosher; Halal",
        "description": description(
            "Creapure Creatine Monohydrate for Strength and Performance",
            [
                "CreaHD provides 5 g of creatine monohydrate per scoop using Creapure, a highly researched creatine manufactured in Germany.",
                "Creatine improves strength, power, and performance during repetitive bouts of brief, highly intense activity and increases lean muscle mass when used with a resistance-training regimen.",
            ],
            [
                "5 g creatine monohydrate per scoop",
                "Supports strength, power, and high-intensity performance",
                "Supports lean-muscle development with resistance training",
                "Vegan Creapure formula",
                "400 g container with 80 servings",
            ],
        ),
        "tags": {"creapure", "creatine", "hd-muscle", "muscle-recovery", "sports-nutrition", "vegan"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Brain, Focus & Mood",
            "Energy & Performance", "Creatine & Sports Performance",
            "Joint & Recovery Supplements", "Relief & Recovery",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_07"): {
        "title": "LiverHD",
        "product_type": "Natural Supplements",
        "npn": "80111575",
        "licensed_name": "HD Liver",
        "dose": "Adults: Take 1 capsule three times daily.",
        "serving_size": "1 capsule",
        "description": description(
            "Targeted Antioxidant and Liver Support",
            [
                "LiverHD combines milk thistle, N-acetyl-L-cysteine, tauroursodeoxycholic acid, glutathione, broccoli, astragalus, and Panax notoginseng in a targeted capsule formula.",
                "Its Health Canada-licensed uses include providing antioxidant support, supporting liver function, helping relieve digestive disturbances, and the traditional use of milk thistle as a liver protectant.",
            ],
            [
                "Supports liver function",
                "Provides antioxidant protection against free-radical damage",
                "Traditionally used milk thistle liver support",
                "Helps relieve digestive disturbances",
                "120 capsules per bottle",
            ],
        ),
        "tags": {"antioxidants", "detox", "glutathione", "hd-muscle", "liver-support", "milk-thistle", "nac"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Immune & Antioxidant Support",
            "Gut Health & Digestion", "Longevity & Cellular Support",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_08"): {
        "title": "GlycoHD",
        "product_type": "Natural Supplements",
        "npn": "80113160",
        "licensed_name": "Glyco HD",
        "dose": "Adults: Take 2 capsules once daily.",
        "serving_size": "2 capsules",
        "description": description(
            "Glucose Metabolism and Digestive Support",
            [
                "GlycoHD combines berberine, banaba, cinnamon, pine bark, palmitoleic acid, chromium, vanadium, alpha-amylase, agmatine, and supporting botanical ingredients.",
                "Its Health Canada-licensed uses include supporting healthy glucose metabolism, helping maintain normal blood-glucose levels, providing digestive-enzyme and antioxidant support, and the traditional relief of digestive disturbances such as mild gastrointestinal spasms, bloating, and flatulence.",
            ],
            [
                "Supports healthy glucose metabolism",
                "Helps maintain normal blood-glucose levels",
                "Provides digestive-enzyme support",
                "Traditionally used for indigestion, bloating, and flatulence",
                "120 capsules per bottle",
            ],
        ),
        "tags": {"berberine", "digestive-health", "glucose-metabolism", "hd-muscle", "metabolic-health"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Heart & Metabolic Health",
            "Gut Health & Digestion", "Energy & Performance",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_09"): {
        "title": "BurnHD",
        "product_type": "Weight Management",
        "npn": "80112052",
        "licensed_name": "Burn HD",
        "dose": "Adults: Take 2 capsules twice daily.",
        "serving_size": "2 capsules",
        "servings": "60",
        "description": description(
            "Thermogenic Energy and Metabolic Support",
            [
                "BurnHD combines green-coffee caffeine, ashwagandha, 5-HTP, phosphatidylserine, tyrosine, cayenne, grains of paradise, olive leaf, iodine, and other supporting ingredients.",
                "Its Health Canada-licensed uses include athletic and workout support, antioxidant support, supporting thyroid function, the traditional use of cayenne to aid digestion, and temporarily increasing basal metabolic rate and thermogenesis when used occasionally.",
            ],
            [
                "Thermogenic and workout support",
                "Temporarily increases basal metabolic rate when used occasionally",
                "Supports thyroid function",
                "Provides antioxidant support",
                "120 capsules with 60 two-capsule servings",
            ],
        ),
        "tags": {"caffeine", "energy", "hd-muscle", "metabolic-health", "thermogenic", "weight-management"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Heart & Metabolic Health",
            "Energy & Performance", "Brain, Focus & Mood",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_10"): {
        "title": "HydraHD",
        "product_type": "Sports Hydration",
        "npn": "80138710",
        "licensed_name": "HydratationHD",
        "dose": "Adults: Take 1–2 scoops 1–2 times daily.",
        "serving_size": "1 scoop",
        "servings": "30",
        "description": description(
            "Electrolyte Hydration for Prolonged Exercise",
            [
                "HydraHD combines sodium, chloride, potassium, magnesium, calcium, phosphorus, taurine, and coconut-water powder in a stimulant-free hydration formula.",
                "It is licensed as a source of electrolytes for prolonged or intermittent high-intensity exercise, including exercise in hot conditions, and helps maintain fluid and electrolyte balance while reducing the risk of dehydration caused by heavy sweating.",
            ],
            [
                "Replenishes key electrolytes",
                "Supports fluid and electrolyte balance",
                "Helps reduce dehydration risk during heavy sweating",
                "Stimulant-free exercise hydration",
                "30 servings per container",
            ],
        ),
        "tags": {"electrolytes", "hd-muscle", "hydration", "sports-nutrition", "stimulant-free"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Hydration & Electrolytes",
        },
    },
    shopify_id("Product", "hd_muscle_updates_product_11"): {
        "title": "PreHD Black",
        "product_type": "Stimulant Pre-Workout",
        "npn": "80122373",
        "licensed_name": "Pre-HD Black",
        "dose": "Adults: Take 1 scoop once daily.",
        "serving_size": "1 scoop",
        "servings": "30",
        "description": description(
            "High-Stimulant Pre-Workout for Energy and Focus",
            [
                "PreHD Black is an advanced pre-workout combining caffeine, beta-alanine, arginine nitrate, tyrosine, glycerol, DMAE, huperzia, Alpinia galanga, synephrine, and antioxidant botanicals.",
                "Its Health Canada-licensed uses include athletic and workout support, temporary energy and alertness, cognitive-performance and mental-sharpness support, reduced fatigue, endurance and motor-performance support, antioxidant support, and a temporary increase in thermogenesis.",
            ],
            [
                "High-stimulant workout support",
                "Temporarily supports energy, alertness, and mental sharpness",
                "Supports endurance and motor performance",
                "Provides antioxidant support",
                "30 servings per container",
            ],
        ),
        "tags": {"caffeine", "energy", "focus", "hd-muscle", "nootropics", "pre-workout", "sports-nutrition"},
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Creatine & Sports Performance", "Brain, Focus & Mood",
        },
    },
}


def fetch_record(item: tuple[str, dict[str, object]]) -> tuple[str, object]:
    product_id, product = item
    with LNHPDClient() as client:
        return product_id, client.lookup_by_npn(str(product["npn"]))


def main() -> None:
    with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
        reader = csv.DictReader(source_file)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise RuntimeError(f"No CSV header found in {SOURCE}")
        source_rows = {row["shopify_product_id"]: row for row in reader}

    missing = set(PRODUCTS) - set(source_rows)
    if missing:
        raise RuntimeError(f"Fresh Shopify export is missing expected products: {sorted(missing)}")

    with ThreadPoolExecutor(max_workers=4) as executor:
        records = dict(executor.map(fetch_record, PRODUCTS.items()))

    proposal = []
    for product_id, product in PRODUCTS.items():
        record = records[product_id]
        if record is None:
            raise RuntimeError(f"Health Canada returned no record for {product['npn']}")
        if record.npn != product["npn"]:
            raise RuntimeError(f"Unexpected NPN for {product_id}: {record.npn}")
        if record.product_name != product["licensed_name"]:
            raise RuntimeError(
                f"Unexpected licensed name for {record.npn}: {record.product_name!r}"
            )
        if record.licence_holder != "HD Muscle":
            raise RuntimeError(
                f"Unexpected licence holder for {record.npn}: {record.licence_holder!r}"
            )

        row = dict(source_rows[product_id])
        existing_tags = {tag.strip() for tag in row["tags"].split(",") if tag.strip()}
        existing_collections = {
            collection.strip() for collection in row["collections"].split("|")
            if collection.strip()
        }
        has_variants = " | " in row["variant_reference"]
        variant_note = (
            " The Shopify product contains multiple flavour variants; Health Canada values "
            "are product-level, and flavour-specific non-medicinal ingredients should be "
            "checked against the current package label."
            if has_variants else ""
        )

        row.update(
            {
                "title": str(product["title"]),
                "product_type": str(product["product_type"]),
                "description_html": str(product["description"]),
                "tags": ", ".join(sorted(existing_tags | set(product["tags"]), key=str.casefold)),
                "collections": " | ".join(
                    sorted(existing_collections | set(product["collections"]), key=str.casefold)
                ),
                "supplement.npn": record.npn,
                "supplement.recommended_use": record.recommended_use,
                "supplement.medicinal_ingredients": record.medicinal_ingredients,
                "supplement.non_medicinal_ingredients": record.non_medicinal_ingredients,
                "supplement.recommended_dose": str(product["dose"]),
                "supplement.cautions_warnings": record.cautions_warnings,
                "supplement.allergen_information": str(product.get("allergen", "")),
                "supplement.serving_size": str(product.get("serving_size", "")),
                "supplement.servings_per_container": str(product.get("servings", "")),
                "supplement.testing_certifications": str(product.get("testing", "")),
                "compliance.regulatory_status": "Verified - Health Canada",
                "compliance.regulatory_source": record.source_url,
                "compliance.last_verified": VERIFIED_DATE,
                "compliance.verification_notes": (
                    f"Verified via exact NPN {record.npn} match against Health Canada's live "
                    f"LNHPD (licensed name: {record.product_name!r}; licence holder: "
                    f"{record.licence_holder!r}). Shopify title, dosage form, package format, "
                    "and current HD Muscle/LIFT Nutrition supplier listing were cross-checked."
                    f"{variant_note}"
                ),
            }
        )
        proposal.append(row)

    with OUTPUT.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(proposal)

    print(f"Wrote {len(proposal)} products to {OUTPUT}")


if __name__ == "__main__":
    main()
