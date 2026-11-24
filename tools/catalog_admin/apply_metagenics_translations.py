"""One-off: English title/description for the 30 Metagenics products
imported 2026-08-21, whose content came through in French from the
Shopify Collective feed. Translations below preserve the exact HTML
structure of the source and use standard Health Canada bilingual NPN
monograph English phrasing wherever the French matches a recognized claim.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.models import CSV_COLUMNS

SOURCE = Path("output/metagenics_new_batch_export_20260821.csv")
DESTINATION = Path("output/metagenics_translations_20260821.csv")

# title -> (english_title, english_description_html)
TRANSLATIONS: dict[str, tuple[str, str]] = {
    "Vitamin E + Selenium (Anciennement E-400 Selenium)": (
        "Vitamin E + Selenium (Formerly E-400 Selenium)",
        "<ul>\n<li>Provides antioxidants</li>\n</ul>\n\n<p>Antioxidant for the maintenance of good health.</p>\n",
    ),
    "FolaPro": (
        "FolaPro",
        "<ul>\n<li>Helps prevent neural tube defects</li>\n</ul>\n\n<p>Helps maintain good health and prevent neural tube defects when taken prior to pregnancy and in early pregnancy in individuals with an increased need for folate due to reduced folate metabolism.</p>\n",
    ),
    "Black Cohosh Plus": (
        "Black Cohosh Plus",
        "<ul>\n<li>Helps relieve menopausal symptoms</li>\n</ul>\n\n<ul>\n<li>Black cohosh is used in herbal medicine to help relieve nervous tension and symptoms associated with menopause.</li>\n<li>Black cohosh is used in herbal medicine to help relieve muscle and joint pain associated with rheumatic conditions (such as rheumatoid arthritis, osteoarthritis, and/or fibrosis) and pain associated with neuralgia (such as sciatica).</li>\n</ul>\n",
    ),
    "Indole-3-Carbinol ( Anciennement Meta I 3 C )": (
        "Indole-3-Carbinol (Formerly Meta I 3 C)",
        "<ul>\n<li>Supports healthy estrogen metabolism</li>\n</ul>\n<p>To promote healthy estrogen metabolism and a healthy metabolic ratio.</p>",
    ),
    "Zinc A.G.": (
        "Zinc A.G.",
        "<ul>\n<li>Helps maintain good health</li>\n</ul>\n\n<p>Helps maintain good health<br></p>\n",
    ),
    "SpectraZyme Betaine HCl + Pepsine (Anciennement SpectraZyme METAGEST)": (
        "SpectraZyme Betaine HCl + Pepsin (Formerly SpectraZyme METAGEST)",
        "<ul>\n<li>Provides digestive support</li>\n</ul>\n\n<p>Helps digestion.</p>\n",
    ),
    "SpectraZyme GLUTEN DIGEST": (
        "SpectraZyme GLUTEN DIGEST",
        "<ul>\n<li>Provides digestive support for gluten</li>\n</ul>\n\n<ul>\n<li>May help with the digestion of gluten.</li>\n<li>Supports healthy digestive function.</li>\n</ul>\n",
    ),
    "Serenagen": (
        "Serenagen",
        "<ul>\n<li>To reduce the effects of fatigue</li>\n</ul>\n\n<p>Panax ginseng is used in herbal medicine to help reduce mental fatigue in cases of mental stress.</p>\n",
    ),
    "MetaKids DHA": (
        "MetaKids DHA",
        "<ul>\n<li>Supports brain, eyes, and nerves</li>\n</ul>\n\n<p>Supports the development of the brain, eyes, and nerves in children up to 12 years of age.</p>\n",
    ),
    "OsteoVantiv": (
        "OsteoVantiv",
        "<ul>\n<li>Helps relieve joint pain</li>\n</ul>\n\n<p>Helps relieve joint pain associated with osteoarthritis.</p>\n",
    ),
    "Thyrosol": (
        "Thyrosol",
        "<ul>\n<li>Supports thyroid function</li>\n</ul>\n\n<p>Helps maintain normal functioning of the thyroid gland and thyroid hormone production.</p>\n",
    ),
    "SulforaClear": (
        "SulforaClear",
        "<ul>\n<li>Provides antioxidants against cellular damage</li>\n</ul>\n\n<ul>\n<li>Source of antioxidants that help protect cells against oxidative damage caused by free radicals.</li>\n<li>Contributes to the normal regulation of cell division and specialization.</li>\n</ul>\n",
    ),
    "UltraGI Replenish": (
        "UltraGI Replenish",
        "<ul>\n<li>A source of prebiotic fiber to help stimulate the growth of beneficial bacteria in the gut.</li>\n</ul>\n\n<ul>\n<li>Source of prebiotic fiber to help stimulate the growth of healthy bacteria in the gut.</li>\n<li>Source of dietary fiber, as part of a high-fiber diet, to promote bowel health and regularity.</li>\n<li>Contributes to the normal functioning of the immune system.</li>\n<li>Source of essential amino acids involved in muscle protein synthesis.</li>\n</ul>\n",
    ),
    "Testralin": (
        "Testralin",
        "<ul>\n<li>Provides antioxidants</li>\n</ul>\n\n<p>Provides antioxidants</p>\n",
    ),
    "Axis Endo": (
        "Axis Endo",
        "<ul>\n<li>Helps metabolize nutrients</li>\n</ul>\n\n<ul>\n<li>Contributes to the normal functioning of the immune system.</li>\n<li>Helps maintain the body's ability to metabolize nutrients.</li>\n<li>Provides antioxidants.</li>\n<li>Contributes to the health of hair, nails, mucous membranes, and skin.</li>\n<li>Helps maintain normal iron metabolism, energy production, and supports liver function.</li>\n<li>Contributes to the maintenance of normal muscle function, healthy glucose metabolism, and thyroid gland function.</li>\n<li>Contributes to the formation of red blood cells and their proper function.</li>\n</ul>\n",
    ),
    "MetaRelax": (
        "MetaRelax",
        "<ul>\n<li>Helps maintain adequate muscle function</li>\n</ul>\n\n<ul>\n<li>Contributes to the maintenance of good muscle function, including heart muscle.</li>\n<li>Contributes to energy metabolism.</li>\n<li>Helps maintain the body's ability to metabolize nutrients and maintain normal electrolyte balance.</li>\n</ul>\n",
    ),
    "BCAA Orange Mango Powder": (
        "BCAA Orange Mango Powder",
        "<ul>\n<li>Source of essential amino acids involved in muscle protein synthesis</li>\n</ul>\n\n<ul>\n<li>Training supplement.</li>\n<li>Athletic support.</li>\n<li>Source of essential amino acids for the maintenance of good health.</li>\n<li>Source of essential amino acids involved in muscle protein synthesis.</li>\n<li>Helps build lean muscle (tissue/mass) when combined with regular exercise (weight/resistance training) and a healthy, balanced diet.</li>\n<li>Source of branched-chain amino acids (BCAAs), which participate in protein synthesis.</li>\n</ul>\n",
    ),
    "Metakids D3 Liquid": (
        "MetaKids D3 Liquid",
        "<ul>\n<li>Supports bone health</li>\n</ul>\n\n<ul>\n<li>Contributes to the development and maintenance of bones and teeth.</li>\n<li>Helps in the absorption and use of calcium and phosphorus.</li>\n<li>Adequate calcium intake, along with sufficient vitamin D, a healthy diet, and regular physical activity, may reduce the risk of osteoporosis.</li>\n<li>Helps prevent vitamin D deficiency.</li>\n</ul>\n",
    ),
    "MetaKids Multivitamin (MetaKids Multi Soft Chew)": (
        "MetaKids Multivitamin (MetaKids Multi Soft Chew)",
        "<ul>\n<li>Vitamins - Minerals - Phytonutrients</li>\n</ul>\n\n<ul>\n<li>Contributes to the maintenance of immune and cognitive functions.</li>\n<li>Contributes to the development and maintenance of bones and teeth (particularly during childhood, adolescence, and early adulthood).</li>\n<li>Contributes to normal growth and the maintenance of eyesight, hair, and healthy skin.</li>\n<li>Source of an antioxidant that helps protect cells against damage caused by free radicals.</li>\n<li>Contributes to energy metabolism and helps maintain the body's ability to metabolize nutrients.</li>\n<li>Source of antioxidant for the maintenance of good health.</li>\n</ul>\n",
    ),
    "UltraFlora Baby Probiotic (Metakids Baby Probiotic)": (
        "UltraFlora Baby Probiotic (MetaKids Baby Probiotic)",
        "<ul>\n<li>Supports intestinal and gastrointestinal health</li>\n</ul>\n\n<p>Source of probiotics</p>\n",
    ),
    "Magnesium L-Threonate (Anciennement Mag L-Threonate)": (
        "Magnesium L-Threonate (Formerly Mag L-Threonate)",
        "<ul>\n<li>Helps maintain good muscle function</li>\n</ul>\n\n<ul>\n<li>A factor in the maintenance of good health.</li>\n<li>Helps maintain the body's ability to metabolize nutrients.</li>\n<li>Contributes to the development and maintenance of bones and teeth and to the maintenance of healthy muscle function and tissue formation.</li>\n<li>Contributes to the maintenance of heart muscle function.</li>\n<li>Helps maintain normal electrolyte balance.</li>\n</ul>\n",
    ),
    "EstroFactors": (
        "EstroFactors",
        "<ul>\n<li>Helps support healthy estrogen balance</li>\n</ul>\n\n<ul>\n<li>EstroFactors features BioResponse's patented DIM complex technology. DIM helps support healthy estrogen metabolism and reduce the severity and duration of symptoms associated with recurrent breast discomfort during normal estrogenic cycles in women.</li>\n<li>Source of bioavailable curcumin with enhanced bioavailability for use as an antioxidant for the maintenance of good health.</li>\n<li>Provides antioxidants that help protect against oxidative damage caused by free radicals.</li>\n<li>Helps maintain normal iron metabolism.</li>\n<li>Provides folate (as calcium L-5-methyltetrahydrofolate) and vitamin B12 (as methylcobalamin) to support healthy homocysteine metabolism and cardiovascular health.</li>\n</ul>\n",
    ),
    "Wellness Essentials Brain Health": (
        "Wellness Essentials Brain Health",
        "<ul>\n<li>Targeted support for cognitive function and brain health.</li>\n</ul>\n\n<ul>\n<li>Contributes to the maintenance of normal brain function.</li>\n<li>Supports mood balance.</li>\n<li>Contributes to reducing serum triglycerides and supporting cardiovascular health.</li>\n<li>Helps maintain normal electrolyte balance.</li>\n<li>Provides antioxidants and factors for the maintenance of good health.</li>\n</ul>\n",
    ),
    "Soreness Relief": (
        "Soreness Relief",
        "<p>Helps provide temporary relief of acute muscle and joint pain, including exercise-induced low back pain, as well as the intensity of menstrual cramps.</p>\n<p> </p>\n<p> </p>",
    ),
    "L-Carnitine": (
        "L-Carnitine",
        "<ul>\n<li>Helps support fat metabolism.</li>\n</ul>\n\n<ul>\n<li>Antioxidant.</li>\n<li>Supports fat metabolism.</li>\n</ul>\n",
    ),
    "Metasleep": (
        "MetaSleep",
        "<p>NEW! Biphasic kava melatonin helps you fall asleep and increases sleep time.</p><br><ul>\n<br><li>Biphasic melatonin combined with kava helps you fall asleep and increases sleep duration.<br><br>\n</li>\n<br>\n</ul><br><p>MetaSleep™ is formulated with a clinically studied biphasic melatonin to help you fall asleep and extend your sleep cycle, and with kava to relax by calming the mind and body. Thanks to MetaSleep's progressive-release technology, your body absorbs 50% of the melatonin within the first hour and the rest over a period of more than 5 hours, to promote healthy sleep.</p><br><p>Melatonin promotes a natural sleep-wake cycle and helps relieve occasional insomnia.</p><br><p>Kava promotes mental calm during periods of stress and improves sleep quality1.</p>",
    ),
    "Immune Active": (
        "Immune Active",
        "<ul>\n<li>Contains quercetin, NAC, zinc, EGCG, and vitamin C.</li>\n</ul>\n\n<ul>\n<li>Helps support the immune system.</li>\n<li>Source of an antioxidant that helps protect against oxidative damage caused by free radicals.</li>\n</ul>\n",
    ),
    "Quercetin 500": (
        "Quercetin 500",
        "<ul>\n<li>Contains 500 mg of the bioflavonoid quercetin</li>\n</ul>\n\n<p>Source of antioxidants.</p>\n",
    ),
    "Concentrated Ultra Prostagen": (
        "Concentrated Ultra Prostagen",
        "<ul>\n<li>Contributes to prostate health.</li>\n</ul>\n\n<ul>\n<li>Helps relieve urological symptoms (e.g., weak or frequent urine flow) associated with mild to moderate benign prostatic hyperplasia (BPH).</li>\n<li>Contributes to the maintenance of overall health and immune function.</li>\n<li>Provides antioxidants for the maintenance of good health.</li>\n</ul>\n",
    ),
}


with SOURCE.open(newline="", encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

by_title = {r["title"]: r for r in rows}
missing = [t for t in TRANSLATIONS if t not in by_title]
if missing:
    raise SystemExit(f"Titles not found in fresh export (re-check import): {missing}")

out_rows = []
for old_title, (new_title, new_html) in TRANSLATIONS.items():
    live = by_title[old_title]
    row = {col: "" for col in CSV_COLUMNS}
    row["shopify_product_id"] = live["shopify_product_id"]
    row["shopify_updated_at"] = live["shopify_updated_at"]
    row["editable_fields_hash"] = live["editable_fields_hash"]
    row["title"] = new_title
    row["description_html"] = new_html
    out_rows.append(row)

with DESTINATION.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(out_rows)

print(f"Wrote {len(out_rows)} translated row(s) to {DESTINATION}")
print("Excluded from this batch (needs a decision, not just translation): 'SOLDE - Essential Defense'")
