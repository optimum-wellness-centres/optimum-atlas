"""Build a scoped content proposal for the 2026-08-12 XYMOGEN/Eversio imports."""
from __future__ import annotations

import csv
from html import escape
from pathlib import Path

from catalog_admin.models import CSV_COLUMNS


SOURCE = Path("output/catalog_export_xymogen_eversio_post_apply_20260812.csv")
ORIGINAL_SOURCE = Path("output/catalog_export_new_xymogen_eversio_20260812.csv")
REGULATORY_SOURCE = Path("output/xymogen_eversio_regulatory_20260812.csv")
DESTINATION = Path("output/xymogen_eversio_update_20260812.csv")


def description(intro: str, bullets: list[str], details: str) -> str:
    items = "".join(f"<li>{escape(item)}</li>" for item in bullets)
    return (
        f"<p>{escape(intro)}</p>"
        f"<h3>Key features</h3><ul>{items}</ul>"
        f"<p>{escape(details)}</p>"
    )


CONTENT: dict[str, dict[str, object]] = {
    # Eversio Wellness
    "Lion's Mane (FOCUS Now)": {
        "description": description(
            "FOCUS Now is a concentrated organic lion's mane supplement made from an 8:1 dual extract of whole fruiting bodies.",
            ["Supports focus, memory and mental clarity", "Provides a high-potency organic mushroom extract", "Made with whole fruiting bodies rather than grain-grown mycelium"],
            "A convenient daily capsule for anyone looking to support cognitive performance, productivity and overall brain health.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Cognitive Health", "Brain Health", "Focus"],
    },
    "Turkey Tail (DEFEND Now)": {
        "description": description(
            "DEFEND Now features a concentrated 12:1 organic turkey tail mushroom extract in a convenient capsule format.",
            ["Supports healthy immune function", "Provides naturally occurring beta-D-glucans", "Supports gut and digestive wellness", "Made from whole fruiting bodies"],
            "Turkey tail is valued for its polysaccharides and antioxidant compounds, making this formula a practical addition to a daily immune-support routine.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Immune Health", "Gut Health", "Antioxidants"],
    },
    "Cordyceps (ENERGIZE Now)": {
        "description": description(
            "ENERGIZE Now delivers an organic 8:1 cordyceps mushroom extract designed for natural, stimulant-free performance support.",
            ["Supports energy and endurance", "Helps support exercise performance and recovery", "Caffeine-free and stimulant-free", "Made from whole fruiting bodies"],
            "Cordyceps is a popular choice for active lifestyles, helping support cellular energy and stamina without relying on caffeine.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Energy & Vitality", "Sports Nutrition", "Recovery", "Caffeine-Free"],
    },
    "4 Mushroom Blend (BALANCE Blend)": {
        "title": "4 Mushroom Blend (The Balance Blend)",
        "description": description(
            "The Balance Blend combines four concentrated organic mushroom extracts for calm, resilience and everyday wellness.",
            ["Reishi 15:1 dual extract", "Lion's mane 8:1 dual extract", "Maitake 8:1 extract", "Shiitake 8:1 extract"],
            "Mix the powder into coffee, tea, smoothies or food as an easy way to support relaxation, immune health, focus and a balanced response to daily stress.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Stress Support", "Relaxation", "Sleep", "Immune Health", "Powder"],
    },
    "5 Mushroom Blend": {
        "title": "5 Mushroom Blend (The Metabolic Blend)",
        "description": description(
            "The Metabolic Blend brings together five concentrated organic mushroom extracts to support healthy aging and whole-body wellness.",
            ["Cordyceps for energy support", "Reishi for stress balance", "Maitake for metabolic and immune support", "Lion's mane for cognitive support", "Tremella for skin hydration support"],
            "This versatile powder is designed for daily use and offers broad support for vitality, immune function, metabolic wellness and healthy-looking skin.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Metabolic Health", "Immune Health", "Women's Health", "Skin Health", "Healthy Aging", "Powder"],
    },
    "Maitake - Extrait 8:1": {
        "title": "Maitake - 8:1 Extract",
        "description": description(
            "Eversio Maitake provides a potent 8:1 organic extract made from whole maitake fruiting bodies.",
            ["Supports healthy immune function", "Supports healthy glucose metabolism", "Provides naturally occurring beta-glucans", "Organic whole-fruiting-body extract"],
            "Maitake, traditionally known as the dancing mushroom, is a convenient daily option for metabolic, cardiovascular and immune-system support.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Immune Health", "Metabolic Health", "Cardiovascular Health"],
    },
    "Reishi (CHILL Now)": {
        "description": description(
            "CHILL Now is a high-potency organic reishi supplement featuring a concentrated 15:1 dual extract.",
            ["Supports relaxation and stress resilience", "Helps support restful sleep", "Supports healthy immune function", "Made from whole fruiting bodies"],
            "Reishi is a well-known adaptogenic mushroom and a natural fit for an evening wind-down or daily stress-support routine.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Stress Support", "Relaxation", "Sleep", "Immune Health", "Adaptogens"],
    },
    "Chaga (PROTECT Now)": {
        "description": description(
            "PROTECT Now features a concentrated 8:1 dual extract of wild-harvested organic chaga in convenient capsules.",
            ["Provides antioxidant support", "Helps protect cells against oxidative stress", "Supports healthy immune function", "Concentrated dual-extract format"],
            "Chaga naturally contains antioxidant compounds, including melanin and superoxide dismutase, that support everyday cellular protection.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Antioxidants", "Immune Health", "Cellular Health"],
    },
    "3 Mushroom Blend (Avant AWAKEN Blend)": {
        "title": "3 Mushroom Blend (The Awaken Blend)",
        "description": description(
            "The Awaken Blend combines three concentrated organic mushroom extracts for focus, natural energy and immune support.",
            ["Turkey tail 12:1 extract", "Cordyceps 8:1 extract", "Lion's mane 8:1 dual extract", "Easy-to-mix powdered format"],
            "Add it to coffee, tea, smoothies or food for a simple daily blend supporting mental clarity, stamina, gut wellness and immune function.",
        ),
        "tags": ["Eversio Wellness", "Functional Mushrooms", "Organic", "Cognitive Health", "Energy & Vitality", "Immune Health", "Gut Health", "Powder"],
    },

    # XYMOGEN
    "MemorAll": {
        "description": description(
            "MemorAll is a comprehensive cognitive-support formula combining targeted nutrients and botanicals for memory and healthy brain function.",
            ["Supports memory, learning and mental clarity", "Features ginkgo and bacopa extracts", "Includes acetyl-L-carnitine and sunflower-derived phosphatidylserine", "Provides active B vitamins, including 5-MTHF and methylcobalamin"],
            "The formula addresses several pathways involved in neurological wellness, including antioxidant balance, methylation, mitochondrial function and healthy cerebral circulation.",
        ),
        "tags": ["Xymogen", "Cognitive Health", "Brain Health", "Memory Support", "Phosphatidylserine", "Antioxidants"],
    },
    "Cortisolv": {
        "description": description(
            "Cortisolv is a multi-ingredient botanical formula designed to support a healthy response to everyday stress.",
            ["Supports healthy cortisol regulation", "Helps temporarily reduce perceived stress", "Supports relaxation, sleep and daytime composure", "Features Relora, Sensoril ashwagandha and Suntheanine L-theanine"],
            "Banaba leaf and maral extracts complement the adaptogenic blend, making Cortisolv a well-rounded option for stress-related fatigue, restlessness and sleep disruption.",
        ),
        "tags": ["Xymogen", "Stress Support", "Cortisol", "Relaxation", "Sleep", "Adaptogens", "Ashwagandha", "L-Theanine"],
    },
    "Neu-Max": {
        "description": description(
            "Neu-Max is a targeted formula for cognitive performance and stress resilience.",
            ["Supports focus, alertness and working memory", "Helps support cognitive performance during periods of stress", "Supports healthy catecholamine neurotransmitter levels", "Provides antioxidant support"],
            "Designed for demanding days, Neu-Max supports mental stamina, clarity and a balanced mood without replacing healthy sleep and nutrition.",
        ),
        "tags": ["Xymogen", "Cognitive Health", "Brain Health", "Focus", "Stress Support", "Antioxidants"],
    },
    "Methyl Protect": {
        "description": description(
            "Methyl Protect supplies activated B vitamins and betaine to support healthy methylation and nutrient metabolism.",
            ["Provides active folate as 5-MTHF", "Includes active vitamin B6 and methylcobalamin B12", "Supports red-blood-cell and tissue formation", "Helps the body metabolize carbohydrates, fats and proteins"],
            "This formula is designed for people seeking bioavailable B-vitamin forms that support methyl-group transfer, homocysteine metabolism and everyday wellness.",
        ),
        "tags": ["Xymogen", "Methylation Support", "B Vitamins", "Folate", "Homocysteine Support", "Energy & Vitality"],
    },
    "HistDAO": {
        "description": description(
            "HistDAO provides the diamine oxidase enzyme to support the breakdown of histamine from food in the digestive tract.",
            ["May help reduce symptoms associated with histamine intolerance", "Supports dietary histamine metabolism", "Designed for use around histamine-containing meals"],
            "HistDAO works within the gastrointestinal tract and is intended as targeted digestive support for individuals sensitive to dietary histamine.",
        ),
        "tags": ["Xymogen", "Digestive Health", "GI Support", "Histamine Support", "Enzymes"],
    },
    "GlutAloeMine": {
        "description": description(
            "GlutAloeMine is a soothing powdered formula designed to support and maintain a healthy gastrointestinal lining.",
            ["Features L-glutamine for intestinal-cell support", "Includes aloe vera traditionally used to soothe gastrointestinal irritation", "Supports digestive and immune-cell function", "Easy-to-mix powder"],
            "This formula is well suited to a gut-support routine when digestive tissues need additional nutritional and soothing support.",
        ),
        "tags": ["Xymogen", "GI Support", "Digestive Health", "Gut Health", "L-Glutamine", "Powder"],
    },
    "Opti GHI Sugar and Stevia Free Vanilla Delight": {
        "title": "Opti-GHI Sugar- & Stevia-Free Vanilla Delight",
        "description": description(
            "Opti-GHI Sugar- & Stevia-Free is a comprehensive vanilla protein powder formulated to support gastrointestinal and whole-body nutrition.",
            ["Provides protein, vitamins, minerals and antioxidants", "Includes digestive enzymes to support nutrient metabolism", "Supports liver function and healthy glucose metabolism", "Made without added sugar or stevia"],
            "The formula combines macro- and micronutrients with botanical and digestive support in a convenient shake for structured nutrition programs.",
        ),
        "tags": ["Xymogen", "GI Support", "Digestive Health", "Protein", "Liver Support", "Detoxification", "Sugar-Free", "Stevia-Free", "Powder"],
    },
    "Probiotic 30B": {
        "description": description(
            "Probiotic 30B provides 30 billion CFU from four researched probiotic strains in each capsule.",
            ["Supports a natural, healthy intestinal flora", "Features Lactobacillus and Bifidobacterium strains", "Includes Bifidobacterium lactis HN019", "Convenient once-daily capsule format"],
            "A practical daily probiotic for digestive wellness and intestinal-microbiome support.",
        ),
        "tags": ["Xymogen", "Probiotics", "Gut Health", "Digestive Health", "Microbiome Support"],
    },
    "Saccharomycin DF": {
        "description": description(
            "Saccharomycin DF provides Saccharomyces boulardii, a beneficial probiotic yeast selected for gastrointestinal support.",
            ["Helps reduce the risk of antibiotic-associated diarrhea when used as directed", "Supports healthy intestinal flora", "Stable, acid-resistant probiotic format", "Dairy-free and lactose-free"],
            "Its controlled low-vacuum drying process supports stability without conventional freeze-drying, helping the probiotic remain resilient through the digestive tract.",
        ),
        "tags": ["Xymogen", "Probiotics", "Gut Health", "Digestive Health", "Saccharomyces Boulardii", "Dairy-Free"],
    },
    "CurcuPlex-95": {
        "description": description(
            "CurcuPlex-95 is a concentrated curcumin formula designed for antioxidant and inflammatory-response support.",
            ["Traditionally used in herbal medicine to help relieve inflammation", "Provides antioxidants for the maintenance of good health", "Supports joint comfort and mobility", "Concentrated curcuminoid extract"],
            "A targeted option for people looking to support joints, recovery and cellular protection from oxidative stress.",
        ),
        "tags": ["Xymogen", "Curcumin", "Antioxidants", "Joint Health", "Recovery"],
    },
    "SynovX Protect": {
        "description": description(
            "SynovX Protect combines three joint-support ingredients to help maintain healthy cartilage and comfortable movement.",
            ["Helps relieve joint pain associated with osteoarthritis", "Helps relieve pain associated with knee osteoarthritis", "Helps protect against cartilage deterioration", "Supports healthy cartilage and joints"],
            "Designed for active living and long-term mobility, the formula nourishes connective tissue while supporting recovery from occasional overuse.",
        ),
        "tags": ["Xymogen", "Joint Health", "Cartilage Support", "Recovery", "Mobility"],
    },
    "S-Acetyl Glutathione": {
        "description": description(
            "S-Acetyl Glutathione provides a stabilized form of glutathione for direct antioxidant support.",
            ["Helps protect cells against oxidative damage from free radicals", "Supports the body's glutathione status", "Supports cellular antioxidant and detoxification pathways"],
            "Glutathione is a naturally occurring tripeptide made from glutamine, cysteine and glycine and plays a central role in the body's antioxidant defences.",
        ),
        "tags": ["Xymogen", "Glutathione", "Antioxidants", "Cellular Health", "Detoxification"],
    },
    "Glucoraphanin Plus Myrosinase": {
        "description": description(
            "Glucoraphanin Plus Myrosinase combines broccoli-derived glucoraphanin with the myrosinase enzyme to support sulforaphane production.",
            ["Provides antioxidant support", "Helps protect cells against oxidative damage caused by free radicals", "Supports the body's natural cellular-defence pathways"],
            "Pairing glucoraphanin with myrosinase helps the body convert this broccoli phytonutrient into its active sulforaphane form.",
        ),
        "tags": ["Xymogen", "Antioxidants", "Cellular Health", "Detoxification", "Sulforaphane"],
    },
    "Antioxidant Activator 30 Capsules (Nrf2 Gene-R8)": {
        "title": "Antioxidant Activator (formerly Nrf2 Gene-R8)",
        "description": description(
            "Antioxidant Activator is a multi-phytonutrient formula designed to support the body's own antioxidant-defence pathways.",
            ["Source of antioxidants for the maintenance of good health", "Features broccoli-derived glucoraphanin", "Includes green tea, curcumin and pterostilbene", "Supports healthy Nrf2 pathway activity"],
            "This formula offers broad cellular protection by combining complementary plant compounds associated with antioxidant and detoxification responses.",
        ),
        "tags": ["Xymogen", "Antioxidants", "Nrf2", "Cellular Health", "Detoxification", "Curcumin"],
    },
    "CoQmax Ubiquinol": {
        "description": description(
            "CoQmax Ubiquinol supplies the reduced, readily absorbed form of coenzyme Q10 for antioxidant and cellular-energy support.",
            ["Provides stabilized Kaneka QH ubiquinol", "Supports antioxidant activity throughout the body", "Supports mitochondrial energy production", "Supports cardiovascular wellness"],
            "Ubiquinol levels and conversion from ubiquinone can decline with age, making this formula a convenient way to maintain CoQ10 intake.",
        ),
        "tags": ["Xymogen", "CoQ10", "Cardiovascular Health", "Energy & Vitality", "Antioxidants", "Healthy Aging"],
    },
    "Resveratin Plus": {
        "description": description(
            "Resveratin Plus combines three complementary polyphenols for broad antioxidant support.",
            ["Provides resveratrol, quercetin and pterostilbene", "Helps protect cells against oxidative stress", "Supports cardiovascular and healthy-aging routines"],
            "Pterostilbene is a methylated relative of resveratrol, and the three compounds are combined to offer a comprehensive bioflavonoid formula.",
        ),
        "tags": ["Xymogen", "Antioxidants", "Resveratrol", "Quercetin", "Cardiovascular Health", "Healthy Aging"],
    },
    "L-Theanine": {
        "description": description(
            "L-Theanine provides targeted amino-acid support for temporary relaxation without promoting daytime drowsiness.",
            ["Helps temporarily promote relaxation", "Supports a calm yet alert mental state", "Ideal for daytime stress-support routines"],
            "L-theanine is naturally associated with tea and is commonly used to support composure during mentally demanding periods.",
        ),
        "tags": ["Xymogen", "L-Theanine", "Relaxation", "Stress Support", "Focus"],
    },
    "RelaxMax": {
        "description": description(
            "RelaxMax is an unflavoured drink powder formulated to temporarily promote relaxation and a calm, balanced state.",
            ["Features inositol, taurine, magnesium, GABA and Suntheanine L-theanine", "Supports calm neurotransmitter activity", "Mixes easily with water", "Unflavoured and free from added sweeteners"],
            "A flexible powdered option for stress support, evening wind-down routines and periods of mental or emotional tension.",
        ),
        "tags": ["Xymogen", "Relaxation", "Stress Support", "GABA", "Magnesium", "L-Theanine", "Powder", "Unflavoured"],
    },
    "5-MTHF": {
        "description": description(
            "5-MTHF provides Quatrefolic, a bioactive and readily usable form of folate.",
            ["Helps prevent folate deficiency", "Supports red-blood-cell formation", "Helps the body metabolize proteins", "Supports methylation and nervous-system function"],
            "Unlike folic acid, 5-MTHF is already in the active folate form used by the body, making it a practical choice for targeted folate support.",
        ),
        "tags": ["Xymogen", "Folate", "Methylation Support", "B Vitamins", "Red Blood Cell Support"],
    },
    "ActivNutrients": {
        "description": description(
            "ActivNutrients is a comprehensive multivitamin and mineral formula designed to support foundational daily nutrition.",
            ["Provides bioavailable vitamins and chelated minerals", "Supports energy and macronutrient metabolism", "Supports immune, thyroid and muscle function", "Provides antioxidant and connective-tissue support"],
            "Balanced nutrient ratios, active B-vitamin forms, 5-MTHF and Albion mineral chelates make this a broad-spectrum option for everyday micronutrient support.",
        ),
        "tags": ["Xymogen", "Multivitamin", "Vitamins & Minerals", "General Wellness", "Antioxidants", "Energy & Vitality"],
    },
    "NAC": {
        "description": description(
            "NAC provides N-acetyl-L-cysteine, a source of cysteine and a precursor used by the body to produce glutathione.",
            ["Provides antioxidant support", "Supports the body's glutathione production", "Supports natural detoxification pathways", "Supports healthy respiratory function"],
            "A focused antioxidant formula for cellular protection, liver-support routines and everyday exposure to environmental stressors.",
        ),
        "tags": ["Xymogen", "NAC", "Antioxidants", "Liver Support", "Detoxification", "Respiratory Health"],
    },
    "B Activ": {
        "description": description(
            "B Activ is a comprehensive B-vitamin formula featuring physiologically active and readily usable nutrient forms.",
            ["Supports energy metabolism and tissue formation", "Supports red-blood-cell formation", "Supports liver function", "Provides active B6, methylcobalamin B12 and 5-MTHF folate"],
            "The formula also includes benfotiamine, an absorbable form of vitamin B1, and is designed for people seeking robust daily B-complex support.",
        ),
        "tags": ["Xymogen", "B Vitamins", "Energy & Vitality", "Liver Support", "Methylation Support"],
    },
    "Omega MonoPure 1300 EC": {
        "description": description(
            "Omega MonoPure 1300 EC provides EPA and DHA from MaxSimil monoglyceride fish oil in delayed-release softgels.",
            ["Source of omega-3 fatty acids for the maintenance of good health", "Supports cognitive health and brain function", "Supports cardiovascular wellness", "Enhanced-absorption monoglyceride format"],
            "The enteric-coated softgel is designed for efficient delivery and a more comfortable fish-oil experience.",
        ),
        "tags": ["Xymogen", "Omega-3", "Fish Oil", "Cardiovascular Health", "Cognitive Health", "Brain Health"],
    },
    "Xcellent C": {
        "description": description(
            "Xcellent C is a comprehensive vitamin C formula designed for antioxidant, immune and connective-tissue support.",
            ["Provides antioxidant protection", "Supports collagen formation", "Helps maintain healthy bones, cartilage, teeth and gums", "Supports connective tissue, including blood vessels"],
            "A practical daily vitamin C option for immune health, tissue repair and protection against oxidative stress.",
        ),
        "tags": ["Xymogen", "Vitamin C", "Antioxidants", "Immune Health", "Collagen Support", "Bone Health"],
    },
    "OptiFiber": {
        "description": description(
            "OptiFiber provides glucomannan, a soluble fibre derived from konjac root, for digestive and cardiovascular support.",
            ["Helps reduce cholesterol levels", "Provides gentle bulk-forming laxative support", "Helps promote regular bowel movements", "Convenient capsule format"],
            "Glucomannan absorbs water and forms a viscous gel, supporting comfortable regularity when taken with adequate fluid.",
        ),
        "tags": ["Xymogen", "Digestive Health", "Gut Health", "Fiber", "Cardiovascular Health", "Cholesterol Support"],
    },
    "GastrAid": {
        "description": description(
            "GastrAid supports the gastric phase of digestion with hydrochloric acid and complementary digestive factors.",
            ["Helps maintain healthy gastric pH", "Supports digestion, especially of protein-rich meals", "Supports absorption of macro- and micronutrients", "Helps maintain normal gastric flora"],
            "Designed for individuals who need additional upper-digestive support, particularly as natural stomach-acid and pepsin production decline with age.",
        ),
        "tags": ["Xymogen", "Digestive Health", "GI Support", "Digestive Enzymes", "Protein Digestion"],
    },
    "XymoZyme": {
        "description": description(
            "XymoZyme is a broad-spectrum digestive-enzyme formula designed to support the breakdown of everyday foods.",
            ["Supports digestion of fats and carbohydrates", "Supports fibre and lactose digestion", "Vegan-friendly formula", "Convenient capsule format"],
            "A practical enzyme blend for use alongside meals when additional digestive support is desired.",
        ),
        "tags": ["Xymogen", "Digestive Enzymes", "Enzymes", "Digestive Health", "Vegan"],
    },
    "Probiotic 100B": {
        "description": description(
            "Probiotic 100B provides 100 billion CFU from four researched Lactobacillus and Bifidobacterium strains per capsule.",
            ["Supports a natural, healthy intestinal flora", "High-potency probiotic format", "Includes Bifidobacterium lactis HN019", "Convenient once-daily capsule"],
            "A concentrated option for digestive wellness and targeted intestinal-microbiome support.",
        ),
        "tags": ["Xymogen", "Probiotics", "Gut Health", "Digestive Health", "Microbiome Support", "High Potency"],
    },
    "Active Sustain": {
        "description": description(
            "Active Sustain combines targeted nutrients and antioxidants to support the structure, metabolism and function of the brain and nervous system.",
            ["Features NAC, phosphatidylserine and acetyl-L-carnitine", "Includes alpha-lipoic acid and coenzyme Q10", "Supports neurological energy production", "Provides antioxidant and cardiovascular support"],
            "The formula also includes broccoli-derived phytonutrients that support cellular antioxidant and detoxification pathways, offering broad foundational support for healthy brain aging.",
        ),
        "tags": ["Xymogen", "Brain Health", "Cognitive Health", "Antioxidants", "NAC", "Phosphatidylserine", "Healthy Aging"],
    },
    "Liver Protect": {
        "description": description(
            "Liver Protect is a botanical and antioxidant formula designed to support healthy liver function and digestion.",
            ["Supports liver function", "Traditionally used in herbal medicine to help relieve indigestion", "Provides antioxidants for the maintenance of good health", "Helps prevent selenium deficiency"],
            "A targeted option for nutritional support of the liver's everyday metabolic and detoxification roles.",
        ),
        "tags": ["Xymogen", "Liver Support", "Detoxification", "Antioxidants", "Digestive Health"],
    },
    "Magnesium Citrate": {
        "description": description(
            "Magnesium Citrate provides an absorbable form of magnesium for muscle, bone and metabolic support.",
            ["Supports normal muscle function, including the heart muscle", "Supports the development and maintenance of bones and teeth", "Helps metabolize carbohydrates, proteins and fats", "Supports gentle bowel regularity"],
            "Magnesium participates in hundreds of enzyme reactions, making this formula a versatile option for daily mineral support.",
        ),
        "tags": ["Xymogen", "Magnesium", "Minerals", "Muscle Recovery", "Bone Health", "Digestive Health"],
    },
    "Glycinate de fer": {
        "title": "Iron Glycinate",
        "description": description(
            "Iron Glycinate provides a well-tolerated bisglycinate chelate to support healthy iron status.",
            ["Helps prevent iron deficiency and iron-deficiency anemia", "Supports red-blood-cell formation and function", "Supports oxygen transport", "Chelated form designed for efficient absorption and gastrointestinal comfort"],
            "Iron bisglycinate remains stable across digestive pH changes and is less likely than many conventional iron forms to interfere with other minerals.",
        ),
        "tags": ["Xymogen", "Iron", "Minerals", "Red Blood Cell Support", "Energy & Vitality", "Women's Health"],
    },
}


with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
    source_rows = list(csv.DictReader(source_file))

with ORIGINAL_SOURCE.open(newline="", encoding="utf-8-sig") as original_file:
    original_title_by_id = {
        row["shopify_product_id"]: row["title"] for row in csv.DictReader(original_file)
    }

with REGULATORY_SOURCE.open(newline="", encoding="utf-8-sig") as regulatory_file:
    regulatory_by_id = {
        row["shopify_product_id"]: row for row in csv.DictReader(regulatory_file)
    }

targets = [row for row in source_rows if row["product_type"] in {"Xymogen", "Eversio Wellness"}]
assert len(targets) == 41, f"Expected 41 target products, found {len(targets)}"
target_original_titles = {
    original_title_by_id[row["shopify_product_id"]] for row in targets
}
assert target_original_titles == set(CONTENT), (
    "Content map does not exactly match live target titles",
    sorted(target_original_titles - set(CONTENT)),
    sorted(set(CONTENT) - target_original_titles),
)

proposal_rows: list[dict[str, str]] = []
for live in targets:
    original_title = original_title_by_id[live["shopify_product_id"]]
    content = CONTENT[original_title]
    row = {column: "" for column in CSV_COLUMNS}
    row["shopify_product_id"] = live["shopify_product_id"]
    row["shopify_updated_at"] = live["shopify_updated_at"]
    row["editable_fields_hash"] = live["editable_fields_hash"]
    if content.get("title") and content["title"] != live["title"]:
        row["title"] = str(content["title"])
    row["description_html"] = str(content["description"])
    current_tags = {tag.strip() for tag in live["tags"].split(",") if tag.strip()}
    desired_tags = current_tags | set(content["tags"])
    row["tags"] = ", ".join(sorted(desired_tags, key=str.casefold))

    # Copy only values retrieved from the exact Health Canada licence record.
    # Serving-size, allergen and certification fields remain untouched when
    # the regulatory source does not provide them; nothing is inferred.
    regulatory = regulatory_by_id[live["shopify_product_id"]]
    for column in CSV_COLUMNS:
        if column.startswith(("supplement.", "compliance.")) and regulatory[column]:
            row[column] = regulatory[column]
    proposal_rows.append(row)

with DESTINATION.open("w", newline="", encoding="utf-8") as destination_file:
    writer = csv.DictWriter(destination_file, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(proposal_rows)

print(f"Wrote {len(proposal_rows)} rows to {DESTINATION}")
