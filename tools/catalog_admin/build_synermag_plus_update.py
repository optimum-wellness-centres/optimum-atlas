"""Build the reviewed Synermag Plus English/regulatory update CSV.

Regulatory values were verified on 2026-08-24 against Health Canada's live
LNHPD record for NPN 80090525. The source export must be a fresh, read-only
Shopify export so the normal stale-row protections remain effective.
"""
from __future__ import annotations

import csv
from pathlib import Path
from catalog_admin.local_settings import setting, shopify_id


SOURCE = Path(setting("synermag_plus_update_source_csv")).expanduser()
OUTPUT = Path(__file__).parent / "output" / "synermag_plus_update_20260824.csv"
PRODUCT_ID = shopify_id("Product", "synermag_plus_update_product_01")

DESCRIPTION_HTML = """<h2>High-Potency Magnesium Support for Muscles, Bones, and Energy Metabolism</h2>
<p>SynerMag Plus combines magnesium from bisglycinate and malate with taurine and active vitamin B6 (pyridoxal-5'-phosphate) in a convenient once-daily capsule.</p>
<p>This Health Canada-licensed formula helps:</p>
<ul>
<li>Support the development and maintenance of bones and teeth</li>
<li>Maintain proper muscle function, including the heart muscle</li>
<li>Maintain normal electrolyte balance</li>
<li>Support energy metabolism, tissue formation, and bone development</li>
<li>Maintain the body's ability to metabolize nutrients</li>
<li>Form red blood cells</li>
</ul>
<p>Each bottle contains 90 capsules.</p>"""


UPDATES = {
    "description_html": DESCRIPTION_HTML,
    "supplement.npn": "80090525",
    "supplement.recommended_use": (
        "Helps in the development and maintenance of bones and teeth. Helps to maintain "
        "proper muscle function, including the heart muscle. Provides/Source of/An "
        "electrolyte (for the maintenance of good health). Helps in energy metabolism, "
        "tissue formation and bone development. Helps to maintain normal electrolyte "
        "balance. Helps to maintain the body's ability to metabolize nutrients. Helps to "
        "form red blood cells."
    ),
    "supplement.medicinal_ingredients": (
        "Vitamin B6 (Pyridoxal 5'-phosphate) - 5 mg\n"
        "Magnesium (Magnesium bisglycinate; Magnesium malate) - 100 mg\n"
        "2-Aminoethanesulfonic acid (Taurine) - 200 mg"
    ),
    "supplement.non_medicinal_ingredients": (
        "Oryza sativa (Rice) hull powder, Stearic Acid, Hypromellose"
    ),
    "supplement.recommended_dose": "Adults: Take 1 capsule once daily.",
    "supplement.cautions_warnings": (
        "Consult a health care practitioner prior to use if you are pregnant or breastfeeding."
    ),
    "supplement.serving_size": "1 capsule",
    "supplement.servings_per_container": "90",
    "compliance.regulatory_status": "Verified - Health Canada",
    "compliance.regulatory_source": (
        "https://health-products.canada.ca/lnhpd-bdpsnh/info?licence=80090525"
    ),
    "compliance.last_verified": "2026-08-24",
    "compliance.verification_notes": (
        "Verified via exact NPN 80090525 match against Health Canada's live LNHPD. "
        "Primary licensed product name: 'SynerMag'; licence holder: "
        "'Athletic - Therapeutic - Pharma (ATP)'; dosage form: capsule. The Shopify "
        "90-capsule product, supplier listing, ingredients, and ATP Lab product page "
        "were cross-checked against the licence record."
    ),
}


def main() -> None:
    with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
        reader = csv.DictReader(source_file)
        fieldnames = reader.fieldnames
        if not fieldnames:
            raise RuntimeError(f"No CSV header found in {SOURCE}")
        matches = [row for row in reader if row["shopify_product_id"] == PRODUCT_ID]

    if len(matches) != 1:
        raise RuntimeError(f"Expected one Synermag Plus row, found {len(matches)}")

    row = matches[0]
    row.update(UPDATES)

    with OUTPUT.open("w", newline="", encoding="utf-8") as output_file:
        writer = csv.DictWriter(output_file, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerow(row)

    print(OUTPUT)


if __name__ == "__main__":
    main()
