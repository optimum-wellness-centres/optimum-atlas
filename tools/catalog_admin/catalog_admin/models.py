"""Shared data model for a Shopify product as seen by catalog_admin.

CSV_COLUMNS is the single source of truth for column order, and
EDITABLE_COLUMNS / READONLY_COLUMNS is the single source of truth for which
columns this tool will ever write back to Shopify. Every other module
(exporter, validators, diff, importer) imports these instead of
re-declaring column names, so the editable/protected boundary can never
drift between modules.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from catalog_admin import metafields as metafields_schema

_TAG_SEP = ", "
_COLLECTION_SEP = " | "
_HTML_TAG_RE = re.compile(r"<[^>]+>")

# Heuristic only: Shopify's Admin GraphQL API has no dedicated field marking
# a product as Shopify-Collective-sourced (confirmed absent as of API
# 2026-07 — no such field exists in the Product object). "Shopify Collective"
# tags are applied by the sync itself in this store, so tag presence is the
# best available signal. Treat as a strong hint, not a guarantee.
_COLLECTIVE_TAG = "shopify collective"

# Only real dose/weight units count toward "strength varies across variants"
# — deliberately excludes count units like "capsules"/"tablets"/"scoop" so a
# plain pack-size variant ("30 Capsules" vs "60 Capsules") is never flagged.
_DOSE_UNIT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(mg|mcg|g|iu|ml)\b", re.IGNORECASE)
_FLAVOR_OPTION_KEYWORDS = ("flavor", "flavour", "taste", "scent")

CSV_COLUMNS: tuple[str, ...] = (
    "shopify_product_id",
    "handle",
    "title",
    "vendor",
    "product_type",
    "status",
    "is_collective",
    "description_html",
    "description_text",
    "tags",
    "collections",
    "seo_title",
    "seo_description",
    "sku_reference",
    "barcode_reference",
    "variant_reference",
    "variant_regulatory_caution",
    "category",
    *[spec.full_key for spec in metafields_schema.OMMC_METAFIELD_SCHEMA],
    "shopify_updated_at",
    "editable_fields_hash",
)

# Fields this tool is ever allowed to write back to Shopify. Everything else
# in CSV_COLUMNS is identification/reference context only — see README.
EDITABLE_COLUMNS: frozenset[str] = frozenset(
    {
        "title",
        "product_type",
        "description_html",
        "tags",
        "collections",
        "seo_title",
        "seo_description",
        *[spec.full_key for spec in metafields_schema.OMMC_METAFIELD_SCHEMA],
    }
)

READONLY_COLUMNS: frozenset[str] = frozenset(CSV_COLUMNS) - EDITABLE_COLUMNS

MetafieldKey = str  # "namespace.key", always one of metafields_schema.OMMC_METAFIELD_SCHEMA

# Blank-cell convention: an empty CSV cell means "leave this field unchanged".
# To explicitly delete/clear a metafield, the cell must contain exactly this
# sentinel. This keeps a blank cell (e.g. a column an LLM didn't touch) from
# ever being misread as "delete this value".
CLEAR_SENTINEL = "__CLEAR__"


def is_clear_sentinel(value: str) -> bool:
    return value.strip() == CLEAR_SENTINEL


@dataclass(frozen=True)
class CollectionMembership:
    id: str
    title: str
    is_manual: bool


@dataclass(frozen=True)
class VariantRef:
    id: str
    title: str
    sku: str
    barcode: str
    options: tuple[tuple[str, str], ...] = ()  # (option name, option value) pairs


@dataclass
class ProductRecord:
    """A product as currently known to Shopify (or as parsed from a CSV row)."""

    product_id: str
    handle: str
    title: str
    vendor: str
    product_type: str
    status: str
    description_html: str
    tags: list[str]
    collections: list[CollectionMembership]
    seo_title: str
    seo_description: str
    category: str
    variants: list[VariantRef]
    metafields: dict[MetafieldKey, str]  # value == "" means not set
    updated_at: str

    @property
    def manual_collections(self) -> list[CollectionMembership]:
        return [c for c in self.collections if c.is_manual]

    @property
    def is_collective(self) -> bool:
        """Heuristic: does this product carry the "Shopify Collective" tag?
        No dedicated API field exists for this (verified against the
        2026-07 Product schema) — treat as a strong hint for conservative
        handling of supplier-controlled fields, not a certainty.
        """
        return any(t.strip().lower() == _COLLECTIVE_TAG for t in self.tags)

    @property
    def variant_regulatory_caution(self) -> str:
        """Non-empty when variants likely represent different formulations,
        strengths, or flavours — a signal that one product-level regulatory
        record (NPN, dose, ingredients) may NOT apply uniformly to every
        variant. Deliberately conservative: pack-size-only variation (e.g.
        "30 Capsules" vs "60 Capsules") is never flagged.
        """
        if len(self.variants) < 2:
            return ""

        reasons: list[str] = []

        flavor_values: set[str] = set()
        for variant in self.variants:
            for name, value in variant.options:
                if any(kw in name.lower() for kw in _FLAVOR_OPTION_KEYWORDS):
                    flavor_values.add(value)
        if len(flavor_values) > 1:
            reasons.append(f"flavour/format varies ({', '.join(sorted(flavor_values))})")

        dose_values: set[tuple[str, str]] = set()
        for variant in self.variants:
            for _, value in variant.options:
                dose_values.update(_DOSE_UNIT_RE.findall(value))
        if len(dose_values) > 1:
            formatted = ", ".join(f"{n}{u}" for n, u in sorted(dose_values))
            reasons.append(f"strength/dose varies ({formatted})")

        if not reasons:
            return ""
        return (
            "Variants differ by: " + "; ".join(reasons)
            + " — verify regulatory metafields apply to every variant before trusting one product-level record."
        )

    @property
    def description_text(self) -> str:
        return _HTML_TAG_RE.sub(" ", self.description_html).strip()

    @property
    def sku_reference(self) -> str:
        return _COLLECTION_SEP.join(v.sku for v in self.variants if v.sku)

    @property
    def barcode_reference(self) -> str:
        return _COLLECTION_SEP.join(v.barcode for v in self.variants if v.barcode)

    @property
    def variant_reference(self) -> str:
        parts = []
        for v in self.variants:
            bits = [v.title]
            if v.sku:
                bits.append(f"SKU:{v.sku}")
            if v.barcode:
                bits.append(f"Barcode:{v.barcode}")
            parts.append(" / ".join(bits))
        return _COLLECTION_SEP.join(parts)

    def to_csv_row(self) -> dict[str, str]:
        row = {
            "shopify_product_id": self.product_id,
            "handle": self.handle,
            "title": self.title,
            "vendor": self.vendor,
            "product_type": self.product_type,
            "status": self.status,
            "is_collective": "true" if self.is_collective else "",
            "description_html": self.description_html,
            "description_text": self.description_text,
            "tags": _TAG_SEP.join(self.tags),
            "collections": _COLLECTION_SEP.join(c.title for c in self.manual_collections),
            "seo_title": self.seo_title,
            "seo_description": self.seo_description,
            "sku_reference": self.sku_reference,
            "barcode_reference": self.barcode_reference,
            "variant_reference": self.variant_reference,
            "variant_regulatory_caution": self.variant_regulatory_caution,
            "category": self.category,
            "shopify_updated_at": self.updated_at,
        }
        for spec in metafields_schema.OMMC_METAFIELD_SCHEMA:
            row[spec.full_key] = self.metafields.get(spec.full_key, "")
        row["editable_fields_hash"] = compute_editable_hash(row)
        return row


def compute_editable_hash(row: dict[str, str]) -> str:
    """Hash of only the editable fields' current values, for precise staleness
    detection alongside shopify_updated_at (see validators.py). Computed over
    EDITABLE_COLUMNS specifically so a protected-field-only change (e.g. a
    Collective inventory sync) never causes a false "stale" flag.
    """
    canonical = "\x1f".join(f"{col}={row.get(col, '')}" for col in sorted(EDITABLE_COLUMNS))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:16]


def parse_tags(raw: str) -> list[str]:
    return [t.strip() for t in raw.split(",") if t.strip()]


def parse_collection_titles(raw: str) -> list[str]:
    return [c.strip() for c in raw.split("|") if c.strip()]


def format_tags(tags: list[str]) -> str:
    return _TAG_SEP.join(tags)


def format_collection_titles(titles: list[str]) -> str:
    return _COLLECTION_SEP.join(titles)
