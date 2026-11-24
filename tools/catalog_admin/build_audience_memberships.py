"""Full-catalog collection-membership refresh (2026-08-19).

Reuses the existing taxonomy classifier from build_navigation_memberships.py
unchanged (Sleep/Nutrition/Recovery/Shop categories) so it catches any
product added or drifted since the 2026-08-12 build, including 41 live
Xymogen/Eversio Wellness products that currently carry zero collections at
all. On top of that, adds a new audience layer for the four life-stage/
audience collections (Prenatal & Maternal, Women, Men, Kids & Family) that
build_navigation_memberships.py never classified algorithmically — those
had only ever been curated by hand.

Per explicit direction: when a product's fit for an audience collection is
genuinely ambiguous, this errs toward including it rather than excluding it.
Kids & Family is left untouched (out of scope; no gap reported there).
"""
from __future__ import annotations

import csv
import re
import sys
from collections import Counter
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.models import CSV_COLUMNS

SOURCE = Path("output/catalog_audience_fix_20260819.csv")
DESTINATION = Path("output/catalog_audience_memberships_20260819.csv")
AUDIT = Path("output/catalog_audience_memberships_audit_20260819.csv")

# --- Taxonomy classifier, unchanged from build_navigation_memberships.py ---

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

# Audience collections are additive on top of the taxonomy above and were
# never part of CONTROLLED, so classify() already leaves them untouched in
# `current`. AUDIENCE below is only used for reporting/audit clarity.
AUDIENCE = {"Prenatal & Maternal", "Women", "Men"}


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

    daily = multivitamin or has(title, r"\b(all-in superfood|mega greens|vitamin d3|vitamin d3\+k2|xcellent c)\b")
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


# --- New audience layer: Prenatal & Maternal / Women / Men ---
# Never algorithmically classified before now; Kids & Family is untouched
# (no reported gap, out of scope). Errs toward inclusion on ambiguous fit,
# per explicit direction, but does not gender-tag plainly unisex products
# (e.g. a creatine SKU is not "Men's" merely because performance supplements
# skew male in the market -- only real title/tag/description signal counts).


def classify_prenatal(row: dict[str, str], tagset: set[str]) -> bool:
    title = row["title"]
    text = searchable(row)
    if has(title, r"\b(prenatal|mama|maternity|pregnan\w*|matern\w*|fertility)\b"):
        return True
    if any(k in t for t in tagset for k in ("prenatal", "pregnan", "matern")):
        return True
    # Ambiguous-but-plausible: explicit prenatal-adjacent recommended-use text.
    if has(text, r"\bsafe (for|during) pregnancy\b", r"\bprenatal vitamin\b"):
        return True
    return False


def classify_women(row: dict[str, str], tagset: set[str], prenatal: bool) -> bool:
    title = row["title"]
    if prenatal:
        # Existing curated pattern: prenatal items have always doubled as
        # Women items too (Prenatal Multi, the Mama teas, etc.).
        return True
    if has(title, r"\b(women'?s?|her)\b"):
        return True
    if any(t in tagset for t in ("women's health", "womens-health", "menopause")):
        return True
    # Ambiguous: hormone-support signal with no competing men's signal.
    if "hormone-support" in tagset and "mens-health" not in tagset and not has(title, r"\b(men'?s?|his|tongkat|alpha jack|testosterone)\b"):
        if has(title, r"\b(estro|dim|myo-inositol|cenitol)\b"):
            return True
    return False


def classify_men(row: dict[str, str], tagset: set[str]) -> bool:
    title = row["title"]
    if has(title, r"\b(men'?s?|his|tongkat|alpha jack|testosterone)\b"):
        return True
    if any(t in tagset for t in ("men's health", "mens-health", "testosterone")):
        return True
    return False


def classify_audience(row: dict[str, str], base: set[str]) -> set[str]:
    current = current_collections(row)
    if current & CLINIC or re.match(r"^(MVA|WCB)\b", row["title"], re.IGNORECASE):
        return set()

    tagset = tags(row)
    added: set[str] = set()
    if classify_prenatal(row, tagset):
        added.add("Prenatal & Maternal")
    if classify_women(row, tagset, "Prenatal & Maternal" in added):
        added.add("Women")
    if classify_men(row, tagset):
        added.add("Men")
    return added


with SOURCE.open(newline="", encoding="utf-8-sig") as source_file:
    rows = list(csv.DictReader(source_file))

proposal: list[dict[str, str]] = []
audit_rows: list[dict[str, str]] = []
counts: Counter[str] = Counter()
invariant_errors: list[str] = []
for live in rows:
    before = current_collections(live)
    after = classify(live)
    after |= classify_audience(live, after)
    # Never strip an existing collection based on the title-regex heuristic
    # alone -- per direction, ambiguous cases should stay included rather
    # than be excluded. Only additions from this rescan are applied live;
    # anything the classifier would have removed is left untouched.
    after |= before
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

changed_rows = [r for r in audit_rows if r["additions"] or r["removals"]]
audience_changed = [r for r in changed_rows if any(a in AUDIENCE for a in r["additions"].split(" | ") if a)]

print(f"Wrote {len(proposal)} catalog rows to {DESTINATION}")
print(f"Audit: {AUDIT}")
print(f"\nTotal rows with any collection change: {len(changed_rows)}")
print(f"Rows with an audience-collection (Prenatal & Maternal / Women / Men) addition: {len(audience_changed)}")
print("\nAudience collection counts (all statuses):")
for name in sorted(AUDIENCE):
    print(f"  {counts[name]:>3}  {name}")

print("\n--- Audience-collection additions ---")
for r in audience_changed:
    added = [a for a in r["additions"].split(" | ") if a in AUDIENCE]
    print(f"  [{', '.join(added)}] {r['title']}")

print("\n--- All other (non-audience) changes, for review ---")
for r in changed_rows:
    if r in audience_changed:
        continue
    print(f"  {r['title']}: + {r['additions'] or '(none)'} / - {r['removals'] or '(none)'}")
