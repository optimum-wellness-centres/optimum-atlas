"""Shared data model for a Shopify product as seen by catalog_admin.

CSV_COLUMNS is the single source of truth for column order, and
EDITABLE_COLUMNS / READONLY_COLUMNS is the single source of truth for which
columns this tool will ever write back to Shopify. Every other module
(exporter, validators, diff, importer) imports these instead of
re-declaring column names, so the editable/protected boundary can never
drift between modules.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

from catalog_admin import metafields as metafields_schema

_TAG_SEP = ", "
_COLLECTION_SEP = " | "
_HTML_TAG_RE = re.compile(r"<[^>]+>")

CSV_COLUMNS: tuple[str, ...] = (
    "shopify_product_id",
    "handle",
    "title",
    "vendor",
    "product_type",
    "status",
    "description_html",
    "description_text",
    "tags",
    "collections",
    "seo_title",
    "seo_description",
    "sku_reference",
    "barcode_reference",
    "variant_reference",
    "category",
    *[spec.full_key for spec in metafields_schema.OMMC_METAFIELD_SCHEMA],
    "shopify_updated_at",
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
            "description_html": self.description_html,
            "description_text": self.description_text,
            "tags": _TAG_SEP.join(self.tags),
            "collections": _COLLECTION_SEP.join(c.title for c in self.manual_collections),
            "seo_title": self.seo_title,
            "seo_description": self.seo_description,
            "sku_reference": self.sku_reference,
            "barcode_reference": self.barcode_reference,
            "variant_reference": self.variant_reference,
            "category": self.category,
            "shopify_updated_at": self.updated_at,
        }
        for spec in metafields_schema.OMMC_METAFIELD_SCHEMA:
            row[spec.full_key] = self.metafields.get(spec.full_key, "")
        return row


def parse_tags(raw: str) -> list[str]:
    return [t.strip() for t in raw.split(",") if t.strip()]


def parse_collection_titles(raw: str) -> list[str]:
    return [c.strip() for c in raw.split("|") if c.strip()]


def format_tags(tags: list[str]) -> str:
    return _TAG_SEP.join(tags)


def format_collection_titles(titles: list[str]) -> str:
    return _COLLECTION_SEP.join(titles)
