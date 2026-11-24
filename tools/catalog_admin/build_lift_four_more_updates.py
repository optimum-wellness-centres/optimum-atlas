"""Build the 2026-08-25 cleanup proposal for four late LIFT imports.

The products are matched to their consumer brands from Shopify media and to
Health Canada records from NPNs printed on the current labels.  Regulatory
values are fetched from the live LNHPD API and guarded by exact licensed-name
and licence-holder checks before the update CSV is written.
"""
from __future__ import annotations

import csv
import html
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from catalog_admin.enrichment.health_canada import LNHPDClient
from catalog_admin.local_settings import setting, shopify_id


SOURCE = Path(setting("lift_four_more_updates_source_csv")).expanduser()
OUTPUT = Path(__file__).parent / "output" / "lift_four_more_updates_20260825.csv"
VERIFIED_DATE = "2026-08-25"


def description(heading: str, paragraphs: list[str], bullets: list[str]) -> str:
    parts = [f"<h2>{html.escape(heading)}</h2>"]
    parts.extend(f"<p>{html.escape(paragraph)}</p>" for paragraph in paragraphs)
    if bullets:
        parts.append("<ul>")
        parts.extend(f"<li>{html.escape(bullet)}</li>" for bullet in bullets)
        parts.append("</ul>")
    return "\n".join(parts)


def clean_equivalent_ingredient_rows(npn: str, ingredients: str) -> str:
    """Keep LNHPD equivalent units/standardizations from looking additive."""
    if npn == "80097629":
        replacements = {
            (
                "Vitamin E (D-alpha tocopheryl acetate) - 6.69 mg AT\n"
                "Vitamin E (D-alpha tocopheryl acetate) - 10 IU"
            ): "Vitamin E (D-alpha tocopheryl acetate) - 6.69 mg AT (10 IU)",
            (
                "Vitamin A (Vitamin A palmitate) - 264.4 mcg RAE\n"
                "Vitamin A (Vitamin A palmitate) - 875 IU"
            ): "Vitamin A (Vitamin A palmitate) - 264.4 mcg RAE (875 IU)",
            (
                "Vitamin D (Cholecalciferol) - 8.75 mcg\n"
                "Vitamin D (Cholecalciferol) - 350 IU"
            ): "Vitamin D (Cholecalciferol) - 8.75 mcg (350 IU)",
        }
        for old, new in replacements.items():
            ingredients = ingredients.replace(old, new)
    if npn == "80118324":
        ingredients = ingredients.replace(
            "Ginkgo biloba (Leaf) - 20 mg (standardized to 5% Terpéno-lactones)\n"
            "Ginkgo biloba (Leaf) - 25 %",
            "Ginkgo biloba (Leaf) - 20 mg (standardized to 25% Flavoglycosides "
            "and 5% Terpéno-lactones)",
        )
    return ingredients


# Health Canada returns "N/A" from the English purpose endpoint because this
# licence was submitted in French. Preserve the exact French LNHPD purpose
# rather than silently discarding or paraphrasing the regulated text.
BELIEVE_GREENS_PURPOSE_FR = (
    "Source d'antioxydant. Source d'antioxydant/Un antioxydant qui aide à "
    "protéger contre le stress oxydatif. Source d'antioxydants/Fournis des "
    "antioxydants. Source d'antioxydants/Fournis des antioxydants qui aident "
    "à combattre/à protéger (les cellules) contre/à réduire (les effets "
    "oxydatifs des/les dommages oxydatifs causés par/les dommages cellulaires "
    "causés par) les radicaux libres."
)


PRODUCTS = {
    shopify_id("Product", "lift_four_more_updates_product_01"): {
        "title": "Kids Multi",
        "product_type": "Multivitamins",
        "brand": "SUKU Vitamins",
        "npn": "80090216",
        "licensed_name": "The Complete Children's Multi",
        "licence_holder": "Luvolux Inc.",
        "dose": (
            "Children 3–8 years: Take 2 gummies once daily. Children and "
            "adolescents 9–13 years: Take 2 gummies twice daily. Adolescents "
            "14–18 years: Take 2 gummies three times daily. Take with food, a "
            "few hours before or after taking other medications or natural "
            "health products."
        ),
        "serving_size": "2 gummies",
        "servings": "30",
        "allergen": "Does not contain gluten, soy, milk, or dairy.",
        "description": description(
            "Complete Daily Multivitamin for Kids",
            [
                "SUKU Kids Multi combines 14 essential vitamins and minerals with prebiotic soluble fibre in sugar-free, plant-based gummies.",
                "This Health Canada-licensed multivitamin and multimineral is a source of nutrients that support biological functions involved in maintaining good health.",
            ],
            [
                "14 essential vitamins and minerals",
                "Includes prebiotic soluble fibre",
                "Sugar-free and sugar-alcohol-free",
                "Vegetarian, pectin-based gummies",
                "Tropical Bonanza flavour with 60 gummies per bottle",
            ],
        ),
        "tags": {
            "gummies", "kids-health", "multivitamin", "prebiotic-fiber",
            "suku-vitamins", "sugar-free", "vitamins-minerals",
        },
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Daily Foundations",
            "Multivitamins", "Kids & Family", "Vitamins & Minerals",
            "Immune & Antioxidant Support",
        },
        "seo_title": "SUKU Kids Multi Gummies | Optimum MMC",
        "seo_description": (
            "Sugar-free SUKU Kids Multi gummies with 14 essential vitamins "
            "and minerals plus prebiotic fibre. Health Canada NPN 80090216."
        ),
    },
    shopify_id("Product", "lift_four_more_updates_product_02"): {
        "title": "Women's Multi",
        "product_type": "Multivitamins",
        "brand": "SUKU Vitamins",
        "npn": "80097629",
        "licensed_name": "Essential Women's Multi",
        "licence_holder": "Luvolux Inc.",
        "dose": (
            "Adults: Take 2 gummies once daily. Take with food, a few hours "
            "before or after taking other medications or natural health products."
        ),
        "serving_size": "2 gummies",
        "servings": "30",
        "allergen": (
            "Free from gluten, dairy, tree nuts, shellfish, soy, egg, peanuts, "
            "and sesame."
        ),
        "description": description(
            "Daily Multivitamin Support for Women",
            [
                "SUKU Women's Multi delivers 21 essential micronutrients, including CoQ10 and vitamin K2, in two sugar-free gummies per daily serving.",
                "Its Health Canada-licensed uses include supporting calcium and phosphorus absorption, immune function, cardiovascular health, and the maintenance of healthy hair, nails, skin, bones, and teeth.",
            ],
            [
                "21 vitamins, minerals, and supporting micronutrients",
                "Includes CoQ10 and vitamin K2",
                "Supports immune and cardiovascular health",
                "Supports calcium absorption and bone health",
                "Peach & Pineapple flavour with 60 gummies per bottle",
            ],
        ),
        "tags": {
            "antioxidants", "coq10", "gummies", "multivitamin",
            "suku-vitamins", "vitamin-k2", "vitamins-minerals", "womens-health",
        },
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Daily Foundations",
            "Multivitamins", "Women", "Vitamins & Minerals",
            "Immune & Antioxidant Support", "Heart & Metabolic Health",
            "Longevity & Cellular Support",
        },
        "seo_title": "SUKU Women's Multi Gummies | Optimum MMC",
        "seo_description": (
            "SUKU Women's Multi provides 21 micronutrients including CoQ10 "
            "and vitamin K2. Sugar-free gummies; Health Canada NPN 80097629."
        ),
    },
    shopify_id("Product", "lift_four_more_updates_product_03"): {
        "title": "Superfoods + Greens",
        "product_type": "Greens",
        "brand": "Believe Supplements",
        "npn": "80118324",
        "licensed_name": "Verts",
        "licence_holder": "Believe Supplements",
        "dose": "Adults 19+: Take 1–2 scoops once daily.",
        "serving_size": "1 scoop (10 g)",
        "servings": "30 or 70, depending on variant",
        "allergen": (
            "Manufacturer does not identify this product as peanut-free, "
            "tree-nut-free, shellfish-free, lactose-free, soy-free, or "
            "gluten-free. Check the current flavour label."
        ),
        "testing": "Third-party tested; manufacturer publishes product analyses.",
        "recommended_use": BELIEVE_GREENS_PURPOSE_FR,
        "description": description(
            "Daily Superfoods and Antioxidant Greens",
            [
                "Believe Superfoods + Greens combines more than 50 fruits, vegetables, algae, whole grains, plant extracts, and phytonutrients in a convenient 10 g scoop.",
                "This Health Canada-licensed natural health product is a source of antioxidants that help protect cells against oxidative stress and free-radical damage.",
            ],
            [
                "More than 50 plant-based ingredients",
                "Includes spirulina, barley grass, alfalfa, chlorella, and mixed vegetables",
                "Contains prebiotic inulin",
                "40 calories per 10 g scoop",
                "Available in multiple flavours and 30- or 70-serving formats",
            ],
        ),
        "tags": {
            "antioxidants", "believe-supplements", "greens", "prebiotic-fiber",
            "superfoods", "third-party-tested", "vegan",
        },
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Daily Foundations",
            "Immune & Antioxidant Support", "Gut Health & Digestion",
            "Longevity & Cellular Support", "Energy & Performance",
            "Teas & Wellness Drinks",
        },
        "seo_title": "Believe Superfoods + Greens | Optimum MMC",
        "seo_description": (
            "Believe Superfoods + Greens combines 50+ plant ingredients in "
            "a daily antioxidant powder. Health Canada NPN 80118324."
        ),
    },
    shopify_id("Product", "lift_four_more_updates_product_04"): {
        "title": "Glutamine",
        "product_type": "Individual Amino Acids",
        "brand": "Nova Pharma",
        "npn": "80094096",
        "licensed_name": "Nova Pharma",
        "licence_holder": "Nova-Pharma",
        "dose": (
            "Adults: Take 1 scoop (5 g) once daily. Mix well in 1–2 cups of "
            "liquid immediately before consumption."
        ),
        "serving_size": "1 scoop (5 g)",
        "servings": "80",
        "description": description(
            "Pure L-Glutamine for Exercise Recovery",
            [
                "Nova Pharma Glutamine provides 5 g of pure L-glutamine per unflavoured scoop.",
                "It helps restore plasma glutamine levels depleted after physical stress, assists muscle-cell repair after exercise, and supports digestive and immune-system health after periods of physical stress.",
            ],
            [
                "5 g L-glutamine per scoop",
                "Supports muscle-cell repair after exercise",
                "Helps restore glutamine after prolonged exhaustive exercise",
                "Supports digestive and immune health after physical stress",
                "400 g container with 80 servings",
            ],
        ),
        "tags": {
            "amino-acids", "glutamine", "gut-health", "immune-health",
            "muscle-recovery", "nova-pharma", "sports-nutrition",
        },
        "collections": {
            "Shop All Products", "Nutrition & Vitality", "Energy & Performance",
            "Amino Acids", "Gut Health & Digestion",
            "Immune & Antioxidant Support", "Joint & Recovery Supplements",
            "Relief & Recovery",
        },
        "seo_title": "Nova Pharma Glutamine 400 g | Optimum MMC",
        "seo_description": (
            "Nova Pharma pure L-glutamine provides 5 g per scoop for exercise "
            "recovery, digestive, and immune support. NPN 80094096."
        ),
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
        if record.licence_holder != product["licence_holder"]:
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
            " The Shopify product contains multiple flavour/size variants; "
            "Health Canada values are product-level, and flavour-specific "
            "non-medicinal ingredients should be checked against the current label."
            if has_variants else ""
        )
        source_language_note = (
            " The Health Canada licence was submitted in French; its regulated "
            "purpose and risk text are preserved in the source language."
            if record.npn == "80118324" else ""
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
                "seo_title": str(product["seo_title"]),
                "seo_description": str(product["seo_description"]),
                "supplement.npn": record.npn,
                "supplement.recommended_use": str(
                    product.get("recommended_use", record.recommended_use)
                ),
                "supplement.medicinal_ingredients": clean_equivalent_ingredient_rows(
                    record.npn, record.medicinal_ingredients
                ),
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
                    f"Verified via exact NPN {record.npn} match against Health Canada's "
                    f"live LNHPD (licensed name: {record.product_name!r}; licence holder: "
                    f"{record.licence_holder!r}). Current Shopify media, package format, "
                    f"and {product['brand']}/LIFT Nutrition supplier listing were cross-checked."
                    f"{source_language_note}{variant_note}"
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
