"""Categorize the 29 new Metagenics products (imported 2026-08-21, now with
verified Health Canada NPN/recommended_use/medicinal_ingredients data) using
the same taxonomy classifier as the rest of the catalog, extended with a
Kids & Family audience rule (several are literally "MetaKids"/"Baby"
branded). Scoped only to these 29 IDs -- nothing else in the catalog is
touched.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from pathlib import Path
from catalog_admin.local_settings import shopify_id

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.models import CSV_COLUMNS

SOURCE = Path("output/canprev_categorize_20260824.csv")
BATCH_IDS_FILE = Path("output/metagenics_new_batch_20260821.json")
DELETED_ID = shopify_id("Product", "canprev_categorization_product_01")
DESTINATION = Path("output/canprev_categorization_20260824.csv")
AUDIT = Path("output/canprev_categorization_audit_20260824.csv")

ROOTS = {"Shop All Products", "Sleep & Relaxation", "Nutrition & Vitality", "Relief & Recovery"}
SLEEP = {
    "Sleep Supplements", "Stress & Relaxation", "Magnesium", "Herbal Teas",
    "Aromatherapy & Topicals", "Pillows & Bedding", "Sleep Bundles",
}
NUTRITION_GOALS = {
    "Daily Foundations", "Brain, Focus & Mood", "Gut Health & Digestion",
    "Immune & Antioxidant Support", "Energy & Performance",
    "Joint & Inflammation Support", "Heart & Metabolic Health",
    "Hormone & Reproductive Health", "Healthy Aging & Cellular Support",
}
NUTRITION_TYPES = {
    "Multivitamins", "Vitamins & Minerals", "Protein & Collagen",
    "Creatine & Sports Performance", "Hydration & Electrolytes",
    "Probiotics, Enzymes & Fiber", "Functional Mushrooms",
    "Omega-3 & Fish Oil", "Amino Acids", "Teas & Wellness Drinks",
}
RECOVERY = {
    "Topical Pain Relief", "Hot & Cold Therapy", "Massage & Myofascial Release",
    "Braces & Supports", "Mobility & Rehabilitation", "Posture & Ergonomics",
    "Red Light Therapy", "Joint & Recovery Supplements", "Recovery Bundles",
}
SHOP = {"Skin & Body Care", "Prenatal & Maternal", "Bath, Body & Home", "Bundles"}
CONTROLLED = ROOTS | SLEEP | NUTRITION_GOALS | NUTRITION_TYPES | RECOVERY | SHOP
CLINIC = {"Clinic & Insurance Packages", "Chiropractic Packages", "Physiotherapy Packages"}


def current_collections(row):
    return {part.strip() for part in row["collections"].split("|") if part.strip()}


def tags(row):
    return {t.strip().casefold() for t in row["tags"].split(",") if t.strip()}


def searchable(row):
    # description_text (the actual product-facing claim, e.g. "Helps relieve
    # joint pain") over supplement.recommended_use (Health Canada's full
    # monograph dump, which lists every boilerplate claim a formula's
    # ingredients could support -- almost any multi-mineral product mentions
    # "thyroid gland function" once, purely because it contains iodine, not
    # because it's a hormone product). Falls back to recommended_use only
    # when there's no description yet.
    claim_text = row["description_text"] or row["supplement.recommended_use"]
    return " ".join((
        row["title"], row["product_type"], row["category"], row["tags"],
        claim_text, row["supplement.medicinal_ingredients"],
    )).casefold()


def has(text, *patterns):
    return any(re.search(p, text, re.IGNORECASE) for p in patterns)


def classify(row):
    current = current_collections(row)
    if current & CLINIC or re.match(r"^(MVA|WCB)\b", row["title"], re.IGNORECASE):
        return current

    desired = current - CONTROLLED
    desired.add("Shop All Products")
    title = row["title"].casefold()
    product_type = row["product_type"].casefold()
    category = row["category"].casefold()
    tagset = tags(row)
    text = searchable(row)

    non_ingestible = has(
        title,
        r"\b(cream|spray|tallow|serum|lip balm|inhalers?|shampoo|conditioner|dish soap)\b",
        r"\b(massager|roller|brace|pillow|sheet|tape|tens|flexbar|pulley|therapy (cap|belt|panel))\b",
    ) or "light therapy" in product_type or bool(current & {
        "Topical Pain Relief", "Hot & Cold Therapy", "Massage & Myofascial Release",
        "Braces & Supports", "Posture & Ergonomics", "Red Light Therapy",
    })
    food_or_supplement = (
        bool(row["supplement.npn"])
        or "Nutrition & Vitality" in current
        or "vitamins & supplements" in category
        or "nutrition drinks" in category
        or "sports drinks" in category
        or "tea & infusions" in category
        or product_type in {
            "atp lab", "eversio wellness", "metagenics", "xymogen", "younited wellness",
            "natural supplements", "multivitamins", "vitamins & minerals", "creatine",
            "probiotics & digestive enzymes", "omega supplements", "sports hydration",
            "individual amino acids", "eaa", "general health", "general wellness",
            "protein - isolate", "protein isolate", "beef protein", "collagen",
            "carbohydrates", "stimulant pre-workout", "stress relief", "muscle builders",
            "sleep aid", "magnesium", "preworkout", "greens", "pump product", "gaba",
            "testosterone booster", "vitamin", "antioxidant", "hormone health", "fish oil",
            "insaltd", "zentein nutrition",
        }
        or has(title, r"\b(tea|wellness shot|drink mix|gummies|protein|collagen|electrolyte)\b")
    ) and not non_ingestible

    multivitamin = product_type == "multivitamins" or has(
        title, r"\b(multivitamin|multi - men's|multi - women's|men's multi|women's multi|prenatal multi|activnutrients|phytomulti|opti vitamins|vita hd)\b"
    )
    vitamins_minerals = (product_type in {"vitamins & minerals", "magnesium", "vitamin"} or has(
        title, r"\b(vitamin [a-z0-9]|d3\s*[&+]\s*k2|magnesium|iron glycinate|glycinate de fer|5-mthf|b activ|methyl protect|xcellent c|bone builder|zinc)\b"
    )) and not has(title, r"\blibido\b")
    protein_collagen = product_type in {"protein - isolate", "protein isolate", "beef protein", "collagen", "zentein nutrition"} or has(title, r"\b(protein|collagen|opti-ghi|opti ghi)\b")
    sports = product_type in {"creatine", "eaa", "carbohydrates", "stimulant pre-workout", "preworkout", "muscle builders"} or has(
        title, r"\b(creatine|pre[- ]workout|pre hd|intra hd|carb hd|eaa|l-citrulline|l-leucine|myoprime|bcaa)\b"
    )
    hydration = product_type in {"sports hydration", "insaltd"} or has(title, r"\b(electrolyte|hydration)\b")
    digestive_type = product_type == "probiotics & digestive enzymes" or has(
        title, r"\b(probiotic|probio|prebiofib|enzyme|enzymatik|spectrazyme|zymozyme|optifiber|gastraid|histdao|glutaloemine|saccharomycin|regen-x|ultragi|gluten digest)\b"
    )
    mushrooms = product_type == "eversio wellness" or has(
        title, r"\b(lion's mane|turkey tail|cordyceps|reishi|chaga|maitake|mushroom)\b"
    )
    omega = product_type in {"omega supplements", "fish oil"} or has(title, r"\b(omega|omegagenics|fish oil|spm active)\b")
    amino = product_type in {"individual amino acids", "eaa"} or has(
        title, r"\b(eaa|l-citrulline|l-leucine|l-theanine|glycine|relaxmax|bcaa|amino)\b"
    )
    tea_drink = "tea & infusions" in category or has(title, r"\b(tea|wellness shot|drink mix)\b")

    for condition, collection in (
        (multivitamin, "Multivitamins"), (vitamins_minerals, "Vitamins & Minerals"),
        (protein_collagen, "Protein & Collagen"), (sports, "Creatine & Sports Performance"),
        (hydration, "Hydration & Electrolytes"), (digestive_type, "Probiotics, Enzymes & Fiber"),
        (mushrooms, "Functional Mushrooms"), (omega, "Omega-3 & Fish Oil"),
        (amino, "Amino Acids"), (tea_drink, "Teas & Wellness Drinks"),
    ):
        if condition and food_or_supplement:
            desired.add(collection)

    daily = multivitamin or has(title, r"\b(all-in superfood|mega greens|vitamin d3|vitamin d3\+k2|xcellent c)\b")
    creatine = has(text, r"\bcreatine\b")
    brain = creatine or omega or bool(tagset & {"cognitive health", "brain health", "focus", "memory support", "mood support"}) or has(
        title, r"\b(memorall|neu-max|neuro prime|mind mag|phosphatidylserine|ceralin|omega(genics)? neuro|lion's mane|awaken blend|nmn complex|liposomal nad)\b"
    ) or has(text, r"\bbrain function\b")
    gut = bool(tagset & {"digestive health", "gut health", "probiotics", "microbiome support", "digestive enzymes", "fiber", "protein digestion", "histamine support"}) or digestive_type or has(
        title, r"\b(inside job|gut friendly|glutagenics|zinc carnosine)\b"
    ) or has(text, r"\b(gastrointestinal|bowel health|gluten digestion)\b")
    immune = bool(tagset & {"immune health", "antioxidants", "glutathione", "nac", "detoxification", "respiratory health", "oxidative stress"}) or has(
        title, r"\b(vitamin c|vitamin d|quercetin|nac\b|glutathione|resveratrol|antioxidant|glucoraphanin|liver protect|turkey tail|chaga|defend now|protect now|fiery ginger|immune active|sulforaclear)\b"
    ) or has(text, r"\bimmune (function|system)\b")
    energy = sports or hydration or bool(tagset & {"energy & vitality", "sports nutrition", "muscle recovery", "strength", "caffeine-free"}) or has(
        title, r"\b(energy activator|pick-me-up|mega beets|cordyceps|energize now|adrenrgy|coq10|coqmax)\b"
    ) or has(text, r"\benergy metabolism\b")
    joint = bool(tagset & {"joint health", "cartilage support", "mobility", "spm"}) or has(
        title, r"\b(pro joint|inflam control|curcuplex|synovx|spm active|joint|inflamm|osteovantiv)\b"
    ) or has(text, r"\bjoint pain\b")
    heart = bool(tagset & {"cardiovascular health", "metabolic health", "cholesterol support", "glucose metabolism", "coq10", "omega-3", "fish oil"}) or omega or has(
        title, r"\b(berberine|gluco support|coq10|coqmax|mega beets|maitake|metabolic blend)\b"
    ) or has(text, r"\bcardiovascular health\b")
    hormone = product_type in {"hormone health", "testosterone booster"} or "hormone-support" in tagset or has(
        title, r"\b(prenatal|estro|tongkat|libido|alpha jack|dim with|myo-inositol|cenitol|black cohosh|axis endo|indole-3-carbinol|thyrosol)\b"
    ) or has(text, r"\bestrogen metabolism\b|\bthyroid\b|\bmenopause\b")
    aging = bool(tagset & {"healthy aging", "cellular health", "longevity", "nmn", "nad", "resveratrol", "glutathione", "nrf2"}) or has(
        title, r"\b(nmn|nad\+|resveratrol|glutathione|antioxidant activator|active sustain|coq10|coqmax)\b"
    )
    for condition, collection in (
        (daily, "Daily Foundations"), (brain, "Brain, Focus & Mood"),
        (gut, "Gut Health & Digestion"), (immune, "Immune & Antioxidant Support"),
        (energy, "Energy & Performance"), (joint, "Joint & Inflammation Support"),
        (heart, "Heart & Metabolic Health"), (hormone, "Hormone & Reproductive Health"),
        (aging, "Healthy Aging & Cellular Support"),
    ):
        if condition and food_or_supplement:
            desired.add(collection)

    sleep_signal = bool(current & {
        "Sleep Supplements", "Stress & Relaxation", "Herbal Teas",
        "Aromatherapy & Topicals", "Pillows & Bedding", "Sleep Bundles",
    }) or has(
        title, r"\b(sleep|slumber|midnight|chill now|tran-q|optisom|cortisolv|corti sleep|deep sleep|metasleep)\b"
    ) or has(text, r"\bsleep (time|restriction|quality)\b")
    stress = "Stress & Relaxation" in current or bool(tagset & {"stress support", "stress-support", "relaxation", "adaptogens", "adaptogen", "cortisol", "l-theanine", "gaba"}) or has(
        title, r"\b(ashwagandha|corti stab|cortixia|relaxmax|l-theanine|gaba|nusera|serosyn|cool down|balance blend|serenagen|metarelax)\b"
    ) or has(text, r"\brelieve symptoms of stress\b")
    magnesium = has(title, r"\bmagnesium\b")
    herbal_tea = "Herbal Teas" in current and has(title, r"\b(slumber|midnight|chill|sleep|calm)\b")
    aroma = "Aromatherapy & Topicals" in current or has(title, r"\b(sleep aromatherapy|stress free aromatherapy|magnesium roller)\b")
    bedding = "Pillows & Bedding" in current or "bedding" in category or "pillows" in category
    sleep_bundle = has(title, r"\b(sleep package|calm bundle)\b")
    sleep_supplement = food_or_supplement and (sleep_signal or stress) and not tea_drink and not sleep_bundle
    for condition, collection in (
        (sleep_supplement, "Sleep Supplements"), (stress and food_or_supplement, "Stress & Relaxation"),
        (magnesium, "Magnesium"), (herbal_tea, "Herbal Teas"),
        (aroma, "Aromatherapy & Topicals"), (bedding, "Pillows & Bedding"),
        (sleep_bundle, "Sleep Bundles"),
    ):
        if condition:
            desired.add(collection)
    if sleep_signal or stress or magnesium or herbal_tea or aroma or bedding or sleep_bundle:
        desired.add("Sleep & Relaxation")

    fixed_physical = current & {
        "Topical Pain Relief", "Hot & Cold Therapy", "Massage & Myofascial Release",
        "Braces & Supports", "Posture & Ergonomics", "Red Light Therapy",
    }
    mobility = "Mobility & Rehabilitation" in current and not food_or_supplement
    physical_recovery = bool(fixed_physical) or mobility
    desired.update(fixed_physical)
    if mobility:
        desired.add("Mobility & Rehabilitation")
    recovery_bundle = has(title, r"\bhome recovery bundle\b")
    if joint and food_or_supplement:
        desired.add("Joint & Recovery Supplements")
    if has(title, r"\bsoreness relief\b") and food_or_supplement:
        desired.add("Joint & Recovery Supplements")
    if recovery_bundle:
        desired.add("Recovery Bundles")
    if physical_recovery or recovery_bundle or (joint and food_or_supplement) or has(title, r"\bsoreness relief\b"):
        desired.add("Relief & Recovery")

    skin = "Skin & Body Care" in current or bool(tagset & {"skin health", "skin-health", "beauty", "collagen", "collagen support"}) or has(
        title, r"\b(tallow|serum|lip balm|collagen)\b"
    )
    bath_home = "Bath, Body & Home" in current or product_type in {"shampoo bar", "conditioner bar", "dish soap bar"}
    bundle = "Bundles" in current or has(title, r"\b(bundle|package)\b") and not re.match(r"^(MVA|WCB)\b", row["title"], re.IGNORECASE)
    for condition, collection in (
        (skin, "Skin & Body Care"), (bath_home, "Bath, Body & Home"), (bundle, "Bundles"),
    ):
        if condition:
            desired.add(collection)

    if food_or_supplement:
        desired.add("Nutrition & Vitality")

    return desired


def classify_prenatal(row, tagset):
    title = row["title"]
    text = searchable(row)
    # "fertility" deliberately excluded -- fertility-support (trying to
    # conceive, PCOS management) is a distinct shopping intent from
    # prenatal (pregnancy-safe), and some fertility products are explicitly
    # contraindicated during pregnancy (e.g. CanPrev Prime Fertility's own
    # cautions: "Do not use if you are pregnant or breastfeeding").
    if has(title, r"\b(prenatal|mama|maternity|pregnan\w*|matern\w*)\b"):
        return True
    if any(k in t for t in tagset for k in ("prenatal", "pregnan", "matern")):
        return True
    if has(text, r"\bsafe (for|during) pregnancy\b", r"\bprenatal vitamin\b", r"\bbecoming pregnant\b|\bearly pregnancy\b"):
        return True
    return False


def classify_women(row, tagset, prenatal):
    title = row["title"]
    text = searchable(row)
    if prenatal:
        return True
    if has(title, r"\b(women'?s?|her)\b"):
        return True
    if any(t in tagset for t in ("women's health", "womens-health", "menopause")):
        return True
    if has(title, r"\b(estro|black cohosh)\b") or has(text, r"\bmenopause\b|\bestrogen metabolism\b"):
        return True
    return False


def classify_men(row, tagset):
    title = row["title"]
    if has(title, r"\b(men'?s?|his|tongkat|alpha jack|testosterone)\b"):
        return True
    if any(t in tagset for t in ("men's health", "mens-health", "testosterone")):
        return True
    return False


def classify_kids(row, tagset):
    title = row["title"]
    text = searchable(row)
    # "\bkids?\b" alone misses compound brand names like "MetaKids" -- no
    # word boundary between "Meta" and "Kids" -- so match "kids" at a word
    # *end* too, not just fully standalone.
    if has(title, r"(?:\b|(?<=[a-z]))kids?\b", r"\b(baby|child|children)\b"):
        return True
    if has(text, r"\bchildren\b"):
        return True
    return False


def classify_audience(row, base):
    current = current_collections(row)
    if current & CLINIC or re.match(r"^(MVA|WCB)\b", row["title"], re.IGNORECASE):
        return set()
    tagset = tags(row)
    added = set()
    if classify_prenatal(row, tagset):
        added.add("Prenatal & Maternal")
    if classify_women(row, tagset, "Prenatal & Maternal" in added):
        added.add("Women")
    if classify_men(row, tagset):
        added.add("Men")
    if classify_kids(row, tagset):
        added.add("Kids & Family")
    return added


target_ids = {
    shopify_id("Product", "canprev_categorization_product_02"),  # Prime Fertility Powder
    shopify_id("Product", "canprev_categorization_product_03"),  # Collagen Full Spectrum Peptiplus
    shopify_id("Product", "canprev_categorization_product_04"),  # Vitamin C 1000mg
    shopify_id("Product", "canprev_categorization_product_05"),  # D3 & K2 Drops
    shopify_id("Product", "canprev_categorization_product_06"),  # Magnesium Full Spectrum
}

with SOURCE.open(newline="", encoding="utf-8-sig") as f:
    all_rows = list(csv.DictReader(f))
rows = [r for r in all_rows if r["shopify_product_id"] in target_ids]
print(f"{len(rows)} of {len(target_ids)} target products found in export")

proposal = []
audit_rows = []
for live in rows:
    before = current_collections(live)
    after = classify(live)
    after |= classify_audience(live, after)

    row = {column: "" for column in CSV_COLUMNS}
    row["shopify_product_id"] = live["shopify_product_id"]
    row["shopify_updated_at"] = live["shopify_updated_at"]
    row["editable_fields_hash"] = live["editable_fields_hash"]
    if after != before:
        row["collections"] = " | ".join(sorted(after, key=str.casefold))
    proposal.append(row)
    audit_rows.append({
        "title": live["title"],
        "proposed_collections": " | ".join(sorted(after, key=str.casefold)),
    })

with DESTINATION.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(proposal)

with AUDIT.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=("title", "proposed_collections"))
    writer.writeheader()
    writer.writerows(audit_rows)

print(f"Wrote {len(proposal)} rows to {DESTINATION}")
for r in audit_rows:
    print(f"\n{r['title']}")
    for c in r["proposed_collections"].split(" | "):
        print(f"  - {c}")
