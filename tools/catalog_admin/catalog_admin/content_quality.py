"""Triage diagnostics for LLM-assisted rewriting — deliberately NOT new CSV columns.

Everything here is read-only analysis of already-exported data, used to
produce a companion report (see build_report / cli.py's `export` command)
that tells a human or LLM which products are worth rewriting attention.
None of this feeds back into the editable CSV schema or blocks anything —
these are hints, not validation.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from catalog_admin.models import ProductRecord

WEAK_DESCRIPTION_MIN_CHARS = 40

_FRENCH_MARKERS = (
    "le ", "la ", "les ", "des ", "une ", "un ", "et ", "pour ", "avec ",
    "dans ", "sur ", "produit", "contient", "ingrédients", "ingredients ",
    "aide à", "santé", "utilisation", "conseillée", "poudre", "capsules",
    "à base de", "sans ", "biologique", "naturel", "supplément",
)
_ENGLISH_MARKERS = (
    "the ", "and ", "with ", "for ", "contains", "ingredients", "helps",
    "support", "supports", "product", "supplement", "capsule", "serving",
    "daily", "made in", "free from",
)
_FRENCH_DIACRITIC_RE = re.compile(r"[àâçéèêëîïôùûüÿœæ]", re.IGNORECASE)

_BOILERPLATE_PHRASES = (
    "lorem ipsum", "insert description", "product description here",
    "no description available", "coming soon", "description coming soon",
    "tbd", "to be added", "click here", "description goes here",
    "sample text", "placeholder",
)

_JUNK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("full HTML document pasted into description", re.compile(r"<(html|head|body)[\s>]", re.IGNORECASE)),
    ("Microsoft Word export artifacts", re.compile(r"mso-|class=\"?Mso", re.IGNORECASE)),
    ("doubled HTML entity encoding", re.compile(r"&amp;(amp|nbsp|#\d+);")),
    ("long run of non-breaking spaces", re.compile(r"(?:&nbsp;|\xa0){4,}")),
    ("raw tracking/script tag in description", re.compile(r"<script[\s>]", re.IGNORECASE)),
)

# Leading integer/quantity in a serving-size-like phrase, e.g. "2 capsules",
# "1 scoop (5 g)". Deliberately only checks the FIRST count, not exhaustive
# unit-aware parsing — good enough to catch an obvious mismatch, not to
# adjudicate every phrasing.
_LEADING_COUNT_RE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([a-zA-Zé]+)")
_ANY_COUNT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*([a-zA-Zé]+)")


def looks_french(text: str) -> bool:
    """Heuristic only — no language-detection dependency. Counts French vs
    English marker-word hits and diacritic density; meant to catch obvious
    bilingual/French supplier copy for a human/LLM to review, not to be
    linguistically rigorous.
    """
    if not text.strip():
        return False
    lowered = text.lower()
    french_hits = sum(lowered.count(m) for m in _FRENCH_MARKERS)
    english_hits = sum(lowered.count(m) for m in _ENGLISH_MARKERS)
    diacritic_hits = len(_FRENCH_DIACRITIC_RE.findall(text))
    score = french_hits + diacritic_hits - english_hits
    return score >= 3


_WORD_RE = re.compile(r"[a-zàâçéèêëîïôùûüÿœæ]+", re.IGNORECASE)
_FRENCH_FUNCTION_WORDS = frozenset(
    "le la les des du de et au aux pour avec vous une dans est ou ne pas si sur "
    "lorsque peut cesser consulter utilisé aide".split()
)
_ENGLISH_FUNCTION_WORDS = frozenset(
    "the and of to with for you is or in an if not do use may helps consult".split()
)


def is_predominantly_french(text: str) -> bool:
    """Stricter whole-word check than ``looks_french`` (which matches
    substrings, so e.g. "flora " counts as French "la "). Used as a gate
    before writing regulatory text, where a false positive only means a
    human looks at it and a false negative puts French on the storefront.
    """
    words = [w.lower() for w in _WORD_RE.findall(text)]
    french = sum(w in _FRENCH_FUNCTION_WORDS for w in words)
    english = sum(w in _ENGLISH_FUNCTION_WORDS for w in words)
    return french >= 3 and french > 2 * english


def is_weak_description(text: str) -> bool:
    return len(text.strip()) < WEAK_DESCRIPTION_MIN_CHARS


def has_boilerplate(text: str) -> str | None:
    lowered = text.lower()
    for phrase in _BOILERPLATE_PHRASES:
        if phrase in lowered:
            return phrase
    return None


def formatting_junk(html: str) -> list[str]:
    return [label for label, pattern in _JUNK_PATTERNS if pattern.search(html)]


def serving_consistency_notes(metafields: dict[str, str]) -> list[str]:
    """Flag an obvious mismatch between serving_size and recommended_dose's
    leading counts (e.g. serving_size "1 capsule" vs a dose instruction that
    says "take 2 capsules"). Never attempts a correction — just flags it.
    """
    serving_size = metafields.get("supplement.serving_size", "").strip()
    dose = metafields.get("supplement.recommended_dose", "").strip()
    if not serving_size or not dose:
        return []

    serving_match = _LEADING_COUNT_RE.match(serving_size)
    dose_match = _ANY_COUNT_RE.search(dose)
    if not serving_match or not dose_match:
        return []

    serving_count, serving_unit = serving_match.groups()
    dose_count, dose_unit = dose_match.groups()
    if serving_unit.lower().rstrip("s") != dose_unit.lower().rstrip("s"):
        return []  # different units being compared — not a reliable signal

    if serving_count != dose_count:
        return [
            f"serving_size says {serving_size!r} but recommended_dose leads with "
            f"{dose_count} {dose_unit} — verify these agree."
        ]
    return []


@dataclass
class ContentQualityFlags:
    product_id: str
    title: str
    likely_french: bool = False
    weak_description: bool = False
    boilerplate_phrase: str | None = None
    formatting_junk: list[str] = field(default_factory=list)
    serving_notes: list[str] = field(default_factory=list)
    variant_caution: str = ""

    @property
    def has_any(self) -> bool:
        return bool(
            self.likely_french or self.weak_description or self.boilerplate_phrase
            or self.formatting_junk or self.serving_notes or self.variant_caution
        )


def analyze_product(product: ProductRecord) -> ContentQualityFlags:
    text = product.description_text
    return ContentQualityFlags(
        product_id=product.product_id,
        title=product.title,
        likely_french=looks_french(text),
        weak_description=is_weak_description(text),
        boilerplate_phrase=has_boilerplate(text),
        formatting_junk=formatting_junk(product.description_html),
        serving_notes=serving_consistency_notes(product.metafields),
        variant_caution=product.variant_regulatory_caution,
    )


def build_report(products: list[ProductRecord]) -> str:
    flagged = [f for f in (analyze_product(p) for p in products) if f.has_any]
    lines = [
        f"{len(products)} products scanned, {len(flagged)} flagged for review.",
        "",
        "This is a triage aid, not a validation report — nothing here blocks",
        "export/diff/apply. Heuristics are deliberately conservative; verify",
        "before assuming a flag is correct (or that its absence means a",
        "product needs no attention).",
        "",
        "=" * 40,
        "",
    ]
    for flags in flagged:
        lines.append(f"{flags.title} ({flags.product_id})")
        if flags.likely_french:
            lines.append("  - possibly French/bilingual copy")
        if flags.weak_description:
            lines.append("  - very short/weak description")
        if flags.boilerplate_phrase:
            lines.append(f"  - boilerplate phrase detected: {flags.boilerplate_phrase!r}")
        for junk in flags.formatting_junk:
            lines.append(f"  - formatting junk: {junk}")
        for note in flags.serving_notes:
            lines.append(f"  - {note}")
        if flags.variant_caution:
            lines.append(f"  - {flags.variant_caution}")
        lines.append("")
    return "\n".join(lines)
