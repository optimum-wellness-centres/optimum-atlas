"""Conservative matching between a Shopify product and Health Canada NHP records.

The guiding rule (from the project spec, worth repeating in code): a false
regulatory match is worse than leaving a product marked "Needs review".
Nothing here ever returns "Verified - Health Canada" without an exact NPN
match. Name/brand similarity alone can raise a candidate's confidence but
can never itself produce a verified status.
"""
from __future__ import annotations

import difflib
import re

from catalog_admin.enrichment.models import MatchCandidate, MatchResult, RegulatoryRecord
from catalog_admin.metafields import REGULATORY_STATUS_CHOICES
from catalog_admin.models import ProductRecord

VERIFIED = REGULATORY_STATUS_CHOICES[0]  # "Verified - Health Canada"
SUPPLIER_DATA_ONLY = REGULATORY_STATUS_CHOICES[1]
NEEDS_REVIEW = REGULATORY_STATUS_CHOICES[2]
NOT_APPLICABLE = REGULATORY_STATUS_CHOICES[3]

# Below this fuzzy-name-match confidence, a candidate isn't even worth
# surfacing for manual review.
MIN_CANDIDATE_CONFIDENCE = 0.5

_NPN_RE = re.compile(r"\b(?:NPN\s*[:#]?\s*)?(\d{8})\b", re.IGNORECASE)

# Heuristic, deliberately biased toward inclusion: missing a real supplement
# just means it doesn't get enrichment attention (recoverable later);
# wrongly including a non-supplement is harmless since matching against
# Health Canada candidates would simply find nothing and report
# "Supplier data only" — this never invents or assigns data on its own.
_SUPPLEMENT_CATEGORY_KEYWORDS = ("vitamins & supplements", "dietary supplement", "herbal supplement")
_SUPPLEMENT_PRODUCT_TYPE_KEYWORDS = (
    "supplement", "vitamin", "probiotic", "protein", "collagen", "creatine",
    "electrolyte", "amino acid", "omega", "multivitamin", "greens",
    "pre-workout", "pre workout", "stimulant",
)
_SUPPLEMENT_TAG_KEYWORDS = (
    "supplement", "vitamins", "probiotics", "nhp", "pre-workout",
    "pre workout", "sports-nutrition",
)


def is_likely_supplement(product: ProductRecord) -> bool:
    """Should NPN/regulatory enrichment even be attempted for this product?

    Non-supplement retail products (red-light devices, braces, exercise
    equipment, etc.) should skip Health Canada matching entirely rather
    than being run through it pointlessly.
    """
    if product.metafields.get("supplement.npn", "").strip():
        return True

    category = product.category.lower()
    if any(kw in category for kw in _SUPPLEMENT_CATEGORY_KEYWORDS):
        return True

    product_type = product.product_type.lower()
    if any(kw in product_type for kw in _SUPPLEMENT_PRODUCT_TYPE_KEYWORDS):
        return True

    tags_lower = " ".join(product.tags).lower()
    if any(kw in tags_lower for kw in _SUPPLEMENT_TAG_KEYWORDS):
        return True

    return False


def extract_npn_from_text(text: str) -> str | None:
    """Look for an 8-digit NPN already present in supplier copy (e.g. description)."""
    match = _NPN_RE.search(text)
    return match.group(1) if match else None


def _name_similarity(a: str, b: str) -> float:
    return difflib.SequenceMatcher(None, a.lower().strip(), b.lower().strip()).ratio()


def score_candidate(product: ProductRecord, record: RegulatoryRecord) -> MatchCandidate:
    basis: list[str] = []
    confidence = 0.0

    existing_npn = product.metafields.get("supplement.npn", "").strip()
    if existing_npn and existing_npn == record.npn:
        basis.append("npn_exact")
        confidence = 1.0
        return MatchCandidate(record=record, confidence=confidence, match_basis=tuple(basis))

    name_score = _name_similarity(product.title, record.product_name)
    if name_score > 0.6:
        basis.append("name_fuzzy")
        confidence += name_score * 0.6

    if product.vendor and record.licence_holder:
        if product.vendor.strip().lower() == record.licence_holder.strip().lower():
            basis.append("brand_match")
            confidence += 0.3
        elif _name_similarity(product.vendor, record.licence_holder) > 0.8:
            basis.append("brand_fuzzy")
            confidence += 0.15

    return MatchCandidate(record=record, confidence=min(confidence, 0.99), match_basis=tuple(basis))


def match_product(product: ProductRecord, candidates: list[RegulatoryRecord]) -> MatchResult:
    """Decide a regulatory status for `product` given candidate Health Canada records.

    Never invents a match: an exact NPN match against a candidate is the
    only path to "Verified - Health Canada". Everything else is at best
    "Needs review", surfaced with its candidates for a human to confirm.
    """
    if not candidates:
        return MatchResult(
            product_id=product.product_id,
            status=SUPPLIER_DATA_ONLY,
            matched_record=None,
            notes="No Health Canada candidates found to compare against.",
        )

    scored = sorted(
        (score_candidate(product, r) for r in candidates),
        key=lambda c: c.confidence,
        reverse=True,
    )

    exact_npn_matches = [c for c in scored if "npn_exact" in c.match_basis]
    if len(exact_npn_matches) == 1:
        return MatchResult(
            product_id=product.product_id,
            status=VERIFIED,
            matched_record=exact_npn_matches[0].record,
            candidates=tuple(scored),
            notes="Matched on existing exact NPN.",
        )
    if len(exact_npn_matches) > 1:
        return MatchResult(
            product_id=product.product_id,
            status=NEEDS_REVIEW,
            matched_record=None,
            candidates=tuple(scored),
            notes="Multiple Health Canada records share this NPN — needs manual disambiguation.",
        )

    plausible = [c for c in scored if c.confidence >= MIN_CANDIDATE_CONFIDENCE]
    if not plausible:
        return MatchResult(
            product_id=product.product_id,
            status=SUPPLIER_DATA_ONLY,
            matched_record=None,
            candidates=tuple(scored[:5]),
            notes="No candidate cleared the minimum confidence threshold.",
        )

    return MatchResult(
        product_id=product.product_id,
        status=NEEDS_REVIEW,
        matched_record=None,
        candidates=tuple(plausible[:5]),
        notes="Name/brand similarity only — never sufficient alone for verification.",
    )
