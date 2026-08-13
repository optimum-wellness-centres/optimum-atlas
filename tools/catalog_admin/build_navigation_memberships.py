"""Build a full-catalog manual-collection proposal for the new navigation.

The proposal is intentionally explicit and auditable: it preserves brand,
best-seller, audience and merchandising collections, recomputes the customer-
facing taxonomy, and leaves all clinic-package products untouched.
"""
from __future__ import annotations

import csv
import re
from collections import Counter
from pathlib import Path

from catalog_admin.models import CSV_COLUMNS


SOURCE = Path("output/catalog_navigation_source_20260812.csv")
DESTINATION = Path("output/catalog_navigation_memberships_20260812.csv")
AUDIT = Path("output/catalog_navigation_memberships_audit_20260812.csv")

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


def current_collections(row: dict[str, str]) -> set[str]:
    return {part.strip() for part in row["collections"].split("|") if part.strip()}


def tags(row: dict[str, str]) -> set[str]:
    return {tag.strip().casefold() for tag in row["tags"].split(",") if tag.strip()}


def searchable(row: dict[str, str]) -> str:
    return " ".join(
        (
            row["title"], row["product_type"], row["category"], row["tags"],
            row["supplement.recommended_use"], row["supplement.medicinal_ingredients"],
        )
    ).casefold()


def has(text: str, *patterns: str) -> bool:
    return any(re.search(pattern, text, re.IGNORECASE) for pattern in patterns)


def classify(row: dict[str, str]) -> set[str]:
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

    # Product form/type collections.
    multivitamin = product_type == "multivitamins" or has(
        title, r"\b(multivitamin|multi - men's|multi - women's|men's multi|women's multi|prenatal multi|activnutrients|phytomulti|opti vitamins|vita hd)\b"
    )
    vitamins_minerals = (product_type in {"vitamins & minerals", "magnesium", "vitamin"} or has(
        title, r"\b(vitamin [a-z0-9]|d3\+?k2|magnesium|iron glycinate|glycinate de fer|5-mthf|b activ|methyl protect|xcellent c|bone builder)\b"
    )) and not has(title, r"\blibido\b")
    protein_collagen = product_type in {"protein - isolate", "protein isolate", "beef protein", "collagen", "zentein nutrition"} or has(title, r"\b(protein|collagen|opti-ghi|opti ghi)\b")
    sports = product_type in {"creatine", "eaa", "carbohydrates", "stimulant pre-workout", "preworkout", "muscle builders"} or has(
        title, r"\b(creatine|pre[- ]workout|pre hd|intra hd|carb hd|eaa|l-citrulline|l-leucine|myoprime)\b"
    )
    hydration = product_type in {"sports hydration", "insaltd"} or has(title, r"\b(electrolyte|hydration)\b")
    digestive_type = product_type == "probiotics & digestive enzymes" or has(
        title, r"\b(probiotic|probio|prebiofib|enzyme|enzymatik|spectrazyme|zymozyme|optifiber|gastraid|histdao|glutaloemine|saccharomycin|regen-x)\b"
    )
    mushrooms = product_type == "eversio wellness" or has(
        title, r"\b(lion's mane|turkey tail|cordyceps|reishi|chaga|maitake|mushroom)\b"
    )
    omega = product_type in {"omega supplements", "fish oil"} or has(title, r"\b(omega|omegagenics|fish oil|spm active)\b")
    amino = product_type in {"individual amino acids", "eaa"} or has(
        title, r"\b(eaa|l-citrulline|l-leucine|l-theanine|glycine|relaxmax)\b"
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

    # Goal-oriented nutrition collections.
    daily = multivitamin or has(title, r"\b(all-in superfood|mega greens|vitamin d3|vitamin d3\+k2|xcellent c)\b")
    # Merchandising collections intentionally overlap. Creatine and omega-3s
    # are useful discovery paths for cognitive shoppers as well as performance
    # and heart-health shoppers.
    creatine = has(text, r"\bcreatine\b")
    brain = creatine or omega or bool(tagset & {"cognitive health", "brain health", "focus", "memory support", "mood support"}) or has(
        title, r"\b(memorall|neu-max|neuro prime|mind mag|phosphatidylserine|ceralin|omega(genics)? neuro|lion's mane|awaken blend|nmn complex|liposomal nad)\b"
    )
    gut = bool(tagset & {"digestive health", "gut health", "probiotics", "microbiome support", "digestive enzymes", "fiber", "protein digestion", "histamine support"}) or digestive_type or has(
        title, r"\b(inside job|gut friendly|glutagenics|zinc carnosine)\b"
    )
    immune = bool(tagset & {"immune health", "antioxidants", "glutathione", "nac", "detoxification", "respiratory health", "oxidative stress"}) or has(
        title, r"\b(vitamin c|vitamin d|quercetin|nac\b|glutathione|resveratrol|antioxidant|glucoraphanin|liver protect|turkey tail|chaga|defend now|protect now|fiery ginger)\b"
    )
    energy = sports or hydration or bool(tagset & {"energy & vitality", "sports nutrition", "muscle recovery", "strength", "caffeine-free"}) or has(
        title, r"\b(energy activator|pick-me-up|mega beets|cordyceps|energize now|adrenrgy|coq10|coqmax)\b"
    )
    joint = bool(tagset & {"joint health", "cartilage support", "mobility", "spm"}) or has(
        title, r"\b(pro joint|inflam control|curcuplex|synovx|spm active|joint|inflamm)\b"
    )
    heart = bool(tagset & {"cardiovascular health", "metabolic health", "cholesterol support", "glucose metabolism", "coq10", "omega-3", "fish oil"}) or omega or has(
        title, r"\b(berberine|gluco support|coq10|coqmax|mega beets|maitake|metabolic blend)\b"
    )
    hormone = product_type in {"hormone health", "testosterone booster"} or "hormone-support" in tagset or has(
        title, r"\b(prenatal|estro|tongkat|libido|alpha jack|dim with|myo-inositol|cenitol)\b"
    )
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

    # Sleep and relaxation taxonomy.
    sleep_signal = bool(current & {
        "Sleep Supplements", "Stress & Relaxation", "Herbal Teas",
        "Aromatherapy & Topicals", "Pillows & Bedding", "Sleep Bundles",
    }) or has(
        title, r"\b(sleep|slumber|midnight|chill now|tran-q|optisom|cortisolv|corti sleep|deep sleep)\b"
    )
    stress = "Stress & Relaxation" in current or bool(tagset & {"stress support", "stress-support", "relaxation", "adaptogens", "adaptogen", "cortisol", "l-theanine", "gaba"}) or has(
        title, r"\b(ashwagandha|corti stab|cortixia|relaxmax|l-theanine|gaba|nusera|serosyn|cool down|balance blend)\b"
    )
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

    # Recovery taxonomy. Existing well-scoped physical subcollections are
    # retained via direct membership signals; the noisy former root is not.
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
    if recovery_bundle:
        desired.add("Recovery Bundles")
    if physical_recovery or recovery_bundle or (joint and food_or_supplement):
        desired.add("Relief & Recovery")

    # Shop/life-stage supporting collections.
    skin = "Skin & Body Care" in current or bool(tagset & {"skin health", "skin-health", "beauty", "collagen", "collagen support"}) or has(
        title, r"\b(tallow|serum|lip balm|collagen)\b"
    )
    prenatal = has(title, r"\b(prenatal|mama|maternity|pregnancy)\b")
    bath_home = "Bath, Body & Home" in current or product_type in {"shampoo bar", "conditioner bar", "dish soap bar"}
    bundle = "Bundles" in current or has(title, r"\b(bundle|package)\b") and not re.match(r"^(MVA|WCB)\b", row["title"], re.IGNORECASE)
    for condition, collection in (
        (skin, "Skin & Body Care"), (prenatal, "Prenatal & Maternal"),
        (bath_home, "Bath, Body & Home"), (bundle, "Bundles"),
    ):
        if condition:
            desired.add(collection)

    if food_or_supplement:
        desired.add("Nutrition & Vitality")

    return desired


with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
    rows = list(csv.DictReader(source_file))

proposal: list[dict[str, str]] = []
audit_rows: list[dict[str, str]] = []
counts: Counter[str] = Counter()
unclassified: list[str] = []
invariant_errors: list[str] = []
for live in rows:
    before = current_collections(live)
    after = classify(live)
    for collection in after:
        counts[collection] += 1
    is_clinic = bool(after & CLINIC) or re.match(r"^(MVA|WCB)\b", live["title"], re.IGNORECASE)
    if is_clinic and after != before:
        invariant_errors.append(f"clinic memberships changed: {live['title']}")
    if not is_clinic and "Shop All Products" not in after:
        invariant_errors.append(f"non-clinic product missing Shop All Products: {live['title']}")
    if after & SLEEP and "Sleep & Relaxation" not in after:
        invariant_errors.append(f"sleep child missing Sleep & Relaxation: {live['title']}")
    if after & (NUTRITION_GOALS | NUTRITION_TYPES) and "Nutrition & Vitality" not in after:
        invariant_errors.append(f"nutrition child missing Nutrition & Vitality: {live['title']}")
    if after & RECOVERY and "Relief & Recovery" not in after:
        invariant_errors.append(f"recovery child missing Relief & Recovery: {live['title']}")
    if not is_clinic and len(after - {"Shop All Products"}) == 0:
        unclassified.append(live["title"])

    row = {column: "" for column in CSV_COLUMNS}
    row["shopify_product_id"] = live["shopify_product_id"]
    row["shopify_updated_at"] = live["shopify_updated_at"]
    row["editable_fields_hash"] = live["editable_fields_hash"]
    if after != before:
        row["collections"] = " | ".join(sorted(after, key=str.casefold))
    proposal.append(row)
    audit_rows.append(
        {
            "shopify_product_id": live["shopify_product_id"],
            "title": live["title"],
            "status": live["status"],
            "vendor": live["vendor"],
            "before_collections": " | ".join(sorted(before, key=str.casefold)),
            "proposed_collections": " | ".join(sorted(after, key=str.casefold)),
            "additions": " | ".join(sorted(after - before, key=str.casefold)),
            "removals": " | ".join(sorted(before - after, key=str.casefold)),
        }
    )

if invariant_errors:
    raise SystemExit("Navigation invariant failure:\n  - " + "\n  - ".join(invariant_errors))

with DESTINATION.open("w", newline="", encoding="utf-8") as destination_file:
    writer = csv.DictWriter(destination_file, fieldnames=CSV_COLUMNS)
    writer.writeheader()
    writer.writerows(proposal)

with AUDIT.open("w", newline="", encoding="utf-8") as audit_file:
    fields = ("shopify_product_id", "title", "status", "vendor", "before_collections", "proposed_collections", "additions", "removals")
    writer = csv.DictWriter(audit_file, fieldnames=fields)
    writer.writeheader()
    writer.writerows(audit_rows)

print(f"Wrote {len(proposal)} catalog rows to {DESTINATION}")
print(f"Audit: {AUDIT}")
print("\nCollection counts (all statuses):")
for name in sorted(CONTROLLED | CLINIC, key=str.casefold):
    print(f"  {counts[name]:>3}  {name}")
print(f"\nNon-clinic products with only Shop All: {len(unclassified)}")
for title in unclassified:
    print(f"  - {title}")
