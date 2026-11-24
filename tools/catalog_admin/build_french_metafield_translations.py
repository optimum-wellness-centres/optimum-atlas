"""One-off (2026-11-10): English versions of supplement.* metafields that came
back in French from Health Canada's LNHPD.

Root cause: the enrichment pipeline already requests ``lang=en``, but LNHPD
returns risk/purpose text in the language the licence holder filed in. Several
Quebec licence holders (Nova Pharma, XPN, Believe Supplements, the
"20 Billion Probios" licensee) filed in French only, so their cautions/
warnings and recommended-use text landed on the storefront in French.

This is OMMC-owned metafield data -- NOT Shopify Collective supplier content
(titles/descriptions), which is already English. Translations use standard
Health Canada NNHPD monograph English phrasing and preserve the original
section labels and line structure. Section labels ("Known Adverse Reactions:",
etc.) were already English and are kept verbatim.

Usage:
    python build_french_metafield_translations.py <fresh_export.csv>
then dry-run with ``python -m catalog_admin diff <output>`` before applying.
"""
from __future__ import annotations

import csv
import re
import sys
from pathlib import Path
from catalog_admin.local_settings import shopify_id

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.models import CSV_COLUMNS

DESTINATION = Path("output/french_metafield_translations_20261110.csv")

HCP = "Consult a health care practitioner/health care provider/health care professional/doctor/physician"
POTASSIUM_CI = (
    "Contra-Indications: Do not use this product with other supplements containing "
    "potassium or with other potassium-containing salt substitutes."
)
GREEN_TEA_LIVER = (
    "Rare, unpredictable cases of liver injury associated with green tea extract-containing "
    "products have been reported (in Canada and internationally)."
)
LIVER_STOP = (
    "symptoms of liver trouble such as yellowing of the skin/eyes (jaundice), stomach pain, "
    "dark urine, sweating, nausea, unusual tiredness and/or loss of appetite"
)

# product gid -> {metafield column: english value}
TRANSLATIONS: dict[str, dict[str, str]] = {
    # --- XPN ---
    shopify_id("Product", "french_metafield_translations_product_01"): {  # Vitamin D3+K2
        "supplement.recommended_use": (
            "Vitamin D helps in the development and maintenance of bones and teeth, helps in the "
            "absorption and use of calcium and phosphorus, helps in the formation of strong bones "
            "and teeth, helps to maintain immune function, and helps in the normal process of cell "
            "division. Adequate calcium intake, when taken with vitamin D, a healthy diet, and "
            "regular exercise, may reduce the risk of developing osteoporosis. Helps to prevent "
            "vitamin D deficiency. Vitamin K2 helps in the maintenance of bones. Helps to prevent "
            "vitamin K deficiency."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_02"): {  # Regen-X
        "supplement.recommended_use": (
            "Helps maintain digestive system health following periods of physical stress.\n"
            "Used in herbal medicine to help relieve inflammation of the gastrointestinal tract.\n"
            "Used in herbal medicine to help relieve abdominal pain and a burning sensation in the "
            "stomach. Traditionally used in herbal medicine to relieve mild inflammation of the "
            "gastrointestinal mucosa, e.g. in gastritis, gastric or duodenal ulcer, or enteritis. "
            "Source of antioxidants. Provides antioxidants that help reduce oxidative damage caused "
            "by free radicals."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_03"): {  # Corti Sleep
        "supplement.recommended_use": (
            "Scullcap is traditionally used in herbal medicine to help with sleep (in cases of "
            "restlessness or insomnia due to mental stress).\n"
            "Source of a mineral for the maintenance of good health.\n"
            "Helps to maintain a normal electrolyte balance."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_04"): {  # L-Citrulline
        "supplement.recommended_use": (
            "Workout supplement. Source of an essential amino acid for the maintenance of good "
            "health. Helps to increase muscle mass/lean tissue when used in conjunction with regular "
            "[weight/resistance] training and a balanced diet."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_05"): {  # Opti Vitamins
        "supplement.cautions_warnings": (
            f"Known Adverse Reactions: {GREEN_TEA_LIVER}\n"
            "If you develop symptoms such as sweating, paleness, chills, headache, dizziness and/or "
            "confusion, discontinue use and consult a health care practitioner (as these symptoms "
            "may be caused by low blood sugar).\n"
            "Store in a cool, dry place away from light.\n"
            "Cautions and Warnings: If you are taking prescription medications, consult a health "
            "care practitioner prior to use, as resveratrol may alter the effectiveness of these "
            "medications.\n"
            "If you have a liver disorder, consult a health care practitioner prior to use. "
            f"Discontinue use if you develop {LIVER_STOP}, and consult a health care practitioner.\n"
            "Consult a health care practitioner prior to use if you are pregnant or breastfeeding.\n"
            "Consult a health care practitioner prior to use if you have an iron deficiency.\n"
            "Consult a health care practitioner prior to use if you are taking medication for high "
            "blood pressure.\n"
            "If you have kidney stones, consult a health care practitioner prior to use.\n"
            "If you have diabetes, consult a health care practitioner prior to use.\n"
            "If you smoke tobacco, consult a health care practitioner prior to use.\n"
            "If you are taking anticoagulants, consult a health care practitioner prior to use.\n"
            "If you have cancer, consult a health care practitioner prior to use.\n"
            "Contra-Indications: Do not use this product if you are taking antibiotics.\n"
            "Do not use this product if you are taking nitroglycerin.\n"
            "Do not use if you are allergic to soy."
        ),
    },
    # --- Nova Pharma ---
    shopify_id("Product", "french_metafield_translations_product_06"): {  # Creatine + Electrolytes
        "supplement.cautions_warnings": (
            "Known Adverse Reactions: Some people may experience diarrhea.\n"
            f"Cautions and Warnings: {HCP} prior to use if you have a kidney disorder. "
            f"{HCP} prior to use if you are pregnant or breastfeeding. "
            "Weight gain may occur when using this product.\n"
            f"{POTASSIUM_CI}"
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_07"): {  # Women's Multi 2.0
        "supplement.cautions_warnings": (
            f"Cautions and Warnings: {HCP} prior to use if you have a history of non-melanoma skin "
            f"cancer. {HCP} prior to use if you have cancer. "
            f"{HCP} prior to use if you are taking anticoagulants.\n"
            f"{POTASSIUM_CI}"
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_08"): {  # Glycine
        "supplement.cautions_warnings": (
            "Cautions and Warnings: Ensure to drink enough fluids before, during, and after exercise.\n"
            "If you are pregnant or breastfeeding, consult a health care practitioner prior to use.\n"
            "Keep out of reach of children.\n"
            "Store in a cool, dry place."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_09"): {  # Men's Multi 2.0
        "supplement.cautions_warnings": (
            f"{POTASSIUM_CI}\n"
            f"Cautions and Warnings: {HCP} prior to use if you have a history of non-melanoma skin "
            f"cancer. {HCP} prior to use if you have cancer. "
            f"{HCP} prior to use if you are taking anticoagulants. "
            f"{HCP} prior to use if you have a kidney disorder and/or diabetes."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_10"): {  # Marine Collagen Complex
        "supplement.cautions_warnings": (
            "Known Adverse Reactions: Gastrointestinal discomfort/disturbances may occur when using "
            "this product.\n"
            f"Cautions and Warnings: {HCP} prior to use if you are pregnant or breastfeeding.\n"
            f"{HCP} if symptoms persist or worsen."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_11"): {  # Electrolytes
        "supplement.cautions_warnings": (
            f"{POTASSIUM_CI}\n"
            f"Cautions and Warnings: {HCP} prior to use if you are pregnant or breastfeeding.\n"
            f"{HCP} prior to use if you are taking antidepressants."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_12"): {  # EAA
        "supplement.cautions_warnings": (
            f"{POTASSIUM_CI}\n"
            f"Cautions and Warnings: {HCP} prior to use if you have a seizure disorder. "
            f"{HCP} prior to use if you are pregnant or breastfeeding."
        ),
    },
    shopify_id("Product", "french_metafield_translations_product_13"): {  # Cortixia
        "supplement.cautions_warnings": (
            "Known Adverse Reactions: Mild gastrointestinal symptoms (nausea, vomiting, cramps) may "
            "occur; if so, discontinue use. Allergic reactions may occur in rare cases; if so, "
            "discontinue use.\n"
            "Cautions and Warnings: If symptoms persist for more than 4 weeks, consult a health care "
            "practitioner. Do not use this product if you are pregnant or breastfeeding. Avoid "
            "taking melatonin, ashwagandha and GABA with alcohol or any other medication or natural "
            "health product with sedative effects. If you have any of the following conditions, "
            "consult a health care practitioner prior to use: asthma, depression, diabetes or "
            "hypoglycemia, cardiovascular disease, kidney disease, liver disease, immune system "
            "disease, migraine, hormonal problems, a blood clotting disorder, or a seizure disorder. "
            "Do not use this product if you are taking any of the following medications: "
            "anticoagulants, anticonvulsants, immunosuppressants, blood pressure medications, "
            "sedatives, hypnotics or psychotropics, or steroids."
        ),
    },
    # --- Believe Supplements ---
    shopify_id("Product", "french_metafield_translations_product_14"): {  # Omega-3 + Antioxidants
        "supplement.recommended_use": (
            "Source of omega-3 fatty acids for the maintenance of good health.\n"
            "Helps support cognitive health and/or brain function. Helps maintain cardiovascular "
            "health.\n"
            "Helps to reduce serum triglycerides/triacylglycerols.\n"
            "Helps support the development of the brain, eyes and nerves in children up to 12 years "
            "of age.\n"
            "Vitamin D helps in the development and maintenance of bones and teeth, and helps in the "
            "absorption and use of calcium and phosphorus.\n"
            "Adequate calcium intake, when taken with vitamin D, a healthy diet, and regular "
            "exercise, may reduce the risk of developing osteoporosis.\n"
            "Vitamin D helps to maintain immune function and helps in the normal process of cell "
            "division.\n"
            "Vitamin E is an antioxidant that helps fight oxidative damage caused by free radicals."
        ),
    },
    shopify_id("Product", "lift_four_more_updates_product_03"): {  # Superfoods + Greens
        "supplement.recommended_use": (
            "Source of antioxidants. An antioxidant that helps protect against oxidative stress. "
            "Provides antioxidants that help fight/protect (cells) against/reduce the oxidative "
            "damage/cell damage caused by free radicals."
        ),
        "supplement.cautions_warnings": (
            "Known Adverse Reactions: May cause mild gastrointestinal discomfort (such as gas, "
            f"bloating and cramps). {GREEN_TEA_LIVER} Discontinue use if hypersensitivity/allergy "
            "occurs.\n"
            "Cautions and Warnings: If you are taking prescription medications, consult a health "
            f"care practitioner prior to use. {HCP} prior to use if you have liver or gallbladder "
            f"disease and/or an intestinal obstruction. Discontinue use if you develop {LIVER_STOP}, "
            f"and consult a health care practitioner/health care provider/health care "
            f"professional/doctor/physician. {HCP} prior to use if you have a liver disorder or an "
            f"iron deficiency. {HCP} prior to use if you are taking medication for diabetes, high "
            "blood pressure or epilepsy. Consult a health care practitioner prior to use if you are "
            "taking cardiac glycosides such as digitalis/digoxin, or blood pressure medication. If "
            "you are taking medications that inhibit peristaltic movement, consult a health care "
            "practitioner prior to use. If you have symptoms such as abdominal pain, nausea, "
            "vomiting or fever, consult a health care practitioner prior to use. "
            f"{HCP} prior to use if you are taking medications or other natural health products, as "
            "pepper and/or piperine may alter their effectiveness. Consult a health care "
            "practitioner/health care provider/health care professional prior to use if you have an "
            "autoimmune disease. Consult a health care practitioner/health care provider/health care "
            "professional prior to use if you have an acute infection. Consult a health care "
            "practitioner prior to use if you have a history of kidney stones. Consult a health care "
            "practitioner prior to use if you are taking anticoagulants or contraceptives, or are on "
            "hormone replacement therapy (HRT). Consult a health care practitioner prior to use if "
            "you are on thyroid replacement therapy. Allergic reactions may occur in people allergic "
            "to plants of the Asteraceae/Compositae/Daisy family.\n"
            "Contra-Indications: Do not use this product if you are pregnant or breastfeeding. Do not "
            "use this product if you have heart disease, high or low blood pressure, a kidney or "
            "liver disorder, diabetes or edema (swelling of the hands, face or feet), or if you are "
            "taking products containing diuretics. Do not use this product if you have high blood "
            "pressure. Do not use this product if you are taking health products that may affect "
            "blood coagulation, as this may increase the risk of spontaneous bleeding. Do not use "
            "this product if you have a history of systemic lupus erythematosus."
        ),
    },
    # --- unbranded ---
    shopify_id("Product", "french_metafield_translations_product_15"): {  # 20 Billion Probios
        "supplement.cautions_warnings": (
            "Cautions and Warnings: If you have fever, vomiting, bloody diarrhea or severe abdominal "
            "pain, consult a health care practitioner prior to use. If symptoms of digestive upset "
            "(e.g. diarrhea) occur, worsen and/or persist beyond 3 days, discontinue use and consult "
            "a health care practitioner. Do not use this product if you are allergic to dairy "
            "products.\n"
            "Contra-Indications: Do not use this product if you have an immune-compromised condition "
            "(e.g. AIDS, lymphoma, patients undergoing long-term corticosteroid treatment)."
        ),
    },
}

FRENCH = re.compile(
    r"\b(les|des|consultez|consulter|vous|avec|pour|peuvent|lorsque|produit|santé|ne pas)\b", re.I
)


def main(source: Path) -> None:
    with source.open(newline="", encoding="utf-8-sig") as f:
        by_id = {r["shopify_product_id"]: r for r in csv.DictReader(f)}

    missing = [pid for pid in TRANSLATIONS if pid not in by_id]
    if missing:
        raise SystemExit(f"Product IDs not in export: {missing}")

    out_rows = []
    for pid, fields in TRANSLATIONS.items():
        live = by_id[pid]
        row = {col: "" for col in CSV_COLUMNS}
        for col in ("shopify_product_id", "shopify_updated_at", "editable_fields_hash"):
            row[col] = live[col]
        for col, english in fields.items():
            if len(FRENCH.findall(live[col])) < 3:
                raise SystemExit(f"{live['title']} {col}: live value no longer looks French; re-check")
            if FRENCH.findall(english):
                raise SystemExit(f"{live['title']} {col}: translation still contains French tokens")
            row[col] = english
        out_rows.append(row)

    DESTINATION.parent.mkdir(exist_ok=True)
    with DESTINATION.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(out_rows)
    print(f"Wrote {len(out_rows)} product row(s) to {DESTINATION}")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    main(Path(sys.argv[1]))
