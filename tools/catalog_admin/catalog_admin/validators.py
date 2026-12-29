"""Validation of an edited CSV against live Shopify state.

Everything here is read-only: it never talks to Shopify itself, it just
reasons about CSV rows plus a pre-fetched CollectionMap and a pre-fetched
dict of live ProductRecords keyed by product_id (both supplied by the
caller, typically diff.py).

Blank-cell convention: a blank cell means "leave unchanged". The sentinel
`models.CLEAR_SENTINEL` ("__CLEAR__") is the only way to explicitly delete a
metafield value. See models.is_clear_sentinel.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date
from enum import Enum
from html.parser import HTMLParser
from urllib.parse import urlparse

from catalog_admin import metafields as metafields_schema
from catalog_admin.collections import CollectionMap
from catalog_admin.models import (
    CSV_COLUMNS,
    EDITABLE_COLUMNS,
    READONLY_COLUMNS,
    ProductRecord,
    is_clear_sentinel,
    parse_collection_titles,
)
from catalog_admin.protected import protected_collection_membership

PRODUCT_GID_RE = re.compile(r"^gid://shopify/Product/\d+$")
TITLE_MAX_LENGTH = 255  # Shopify-enforced hard limit on Product.title
NPN_RE = re.compile(r"^[0-9]{8}$")

# HTML5 void elements never require (or get) a matching closing tag.
_VOID_ELEMENTS = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
})


class _TagBalanceChecker(HTMLParser):
    """Catches broken tag NESTING (mismatched/unclosed tags), not full HTML5
    validity — Shopify tolerates plenty of loose markup, so this only flags
    the kind of breakage that risks visibly corrupting the storefront.
    """

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.stack: list[str] = []
        self.issues: list[str] = []

    def handle_starttag(self, tag: str, attrs: object) -> None:
        if tag not in _VOID_ELEMENTS:
            self.stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in _VOID_ELEMENTS:
            return
        if not self.stack:
            self.issues.append(f"closing tag </{tag}> with no matching open tag")
            return
        if self.stack[-1] == tag:
            self.stack.pop()
        elif tag in self.stack:
            while self.stack and self.stack[-1] != tag:
                self.issues.append(f"<{self.stack[-1]}> was never closed before </{tag}>")
                self.stack.pop()
            if self.stack:
                self.stack.pop()
        else:
            self.issues.append(f"closing tag </{tag}> does not match any open tag")


def find_html_issues(html: str) -> list[str]:
    checker = _TagBalanceChecker()
    checker.feed(html)
    checker.close()
    issues = list(checker.issues)
    if checker.stack:
        issues.append(f"unclosed tag(s): {', '.join(checker.stack)}")
    return issues

# Soft, non-Shopify-enforced merchandising guidance, not a hard API limit —
# kept as warnings only. Shopify does not publicly document a strict
# character cap on descriptionHtml/seo fields as of API 2026-07; any real
# hard limit will surface as a Shopify userError at write time instead.
SEO_TITLE_SOFT_MAX = 70
SEO_DESCRIPTION_SOFT_MAX = 160


class Severity(str, Enum):
    ERROR = "error"
    WARNING = "warning"


@dataclass
class ValidationIssue:
    row_number: int  # 1-based, excluding header
    product_id: str
    field: str
    severity: Severity
    message: str


@dataclass
class ProtectedFieldChange:
    row_number: int
    product_id: str
    field: str
    csv_value: str
    live_value: str


@dataclass
class StaleProduct:
    row_number: int
    product_id: str
    exported_updated_at: str
    live_updated_at: str
    reason: str = "updatedAt"  # "updatedAt", "editable_fields_hash", or "both"


@dataclass
class ValidationReport:
    issues: list[ValidationIssue]
    protected_field_changes: list[ProtectedFieldChange]
    stale_products: list[StaleProduct]

    @property
    def errors(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.ERROR]

    @property
    def warnings(self) -> list[ValidationIssue]:
        return [i for i in self.issues if i.severity == Severity.WARNING]

    def errors_for_row(self, row_number: int) -> list[ValidationIssue]:
        return [i for i in self.errors if i.row_number == row_number]

    def is_stale(self, row_number: int) -> bool:
        return any(s.row_number == row_number for s in self.stale_products)


def _check_header(rows: list[dict[str, str]]) -> list[ValidationIssue]:
    if not rows:
        return []
    missing_cols = set(CSV_COLUMNS) - set(rows[0].keys())
    if not missing_cols:
        return []
    return [
        ValidationIssue(
            row_number=0,
            product_id="",
            field="<header>",
            severity=Severity.ERROR,
            message=f"CSV is missing expected column(s): {', '.join(sorted(missing_cols))}",
        )
    ]


def _validate_row(
    row_number: int, row: dict[str, str], collection_map: CollectionMap
) -> list[ValidationIssue]:
    issues: list[ValidationIssue] = []
    product_id = row.get("shopify_product_id", "").strip()

    if not product_id:
        issues.append(
            ValidationIssue(
                row_number, product_id, "shopify_product_id", Severity.ERROR,
                "shopify_product_id is empty; every row must reference an existing product.",
            )
        )
    elif not PRODUCT_GID_RE.match(product_id):
        issues.append(
            ValidationIssue(
                row_number, product_id, "shopify_product_id", Severity.ERROR,
                f"{product_id!r} is not a well-formed Shopify product GID.",
            )
        )

    title = row.get("title", "")
    if len(title) > TITLE_MAX_LENGTH:
        issues.append(
            ValidationIssue(
                row_number, product_id, "title", Severity.ERROR,
                f"Title is {len(title)} characters; Shopify's limit is {TITLE_MAX_LENGTH}.",
            )
        )

    seo_title = row.get("seo_title", "")
    if seo_title and len(seo_title) > SEO_TITLE_SOFT_MAX:
        issues.append(
            ValidationIssue(
                row_number, product_id, "seo_title", Severity.WARNING,
                f"SEO title is {len(seo_title)} characters (recommended max "
                f"{SEO_TITLE_SOFT_MAX} for search-result display).",
            )
        )
    seo_description = row.get("seo_description", "")
    if seo_description and len(seo_description) > SEO_DESCRIPTION_SOFT_MAX:
        issues.append(
            ValidationIssue(
                row_number, product_id, "seo_description", Severity.WARNING,
                f"SEO description is {len(seo_description)} characters (recommended max "
                f"{SEO_DESCRIPTION_SOFT_MAX} for search-result display).",
            )
        )

    raw_collections = row.get("collections", "")
    titles = [] if is_clear_sentinel(raw_collections) else parse_collection_titles(raw_collections)
    for title_ in titles:
        resolved, error = collection_map.resolve_title(title_)
        if error:
            issues.append(
                ValidationIssue(
                    row_number, product_id, "collections", Severity.ERROR, error
                )
            )
        elif resolved is not None and not resolved.is_manual:
            issues.append(
                ValidationIssue(
                    row_number, product_id, "collections", Severity.ERROR,
                    f"{title_!r} is a smart/automated collection; its membership is "
                    "rule-based and cannot be edited here. Remove it from this column.",
                )
            )

    issues.extend(_validate_npn(row_number, product_id, row))
    issues.extend(_validate_url(row_number, product_id, row))
    issues.extend(_validate_date(row_number, product_id, row))
    issues.extend(_validate_regulatory_status(row_number, product_id, row))
    issues.extend(_validate_description_html(row_number, product_id, row))

    return issues


def _validate_description_html(
    row_number: int, product_id: str, row: dict[str, str]
) -> list[ValidationIssue]:
    raw = row.get("description_html", "")
    if not raw.strip() or is_clear_sentinel(raw):
        return []
    return [
        ValidationIssue(
            row_number, product_id, "description_html", Severity.ERROR,
            f"Malformed HTML: {issue}",
        )
        for issue in find_html_issues(raw)
    ]


def _validate_npn(row_number: int, product_id: str, row: dict[str, str]) -> list[ValidationIssue]:
    value = row.get("supplement.npn", "").strip()
    if not value or is_clear_sentinel(value):
        return []
    if not NPN_RE.match(value):
        return [
            ValidationIssue(
                row_number, product_id, "supplement.npn", Severity.ERROR,
                f"NPN {value!r} must be exactly 8 digits with no 'NPN' prefix.",
            )
        ]
    return []


def _validate_url(row_number: int, product_id: str, row: dict[str, str]) -> list[ValidationIssue]:
    value = row.get("compliance.regulatory_source", "").strip()
    if not value or is_clear_sentinel(value):
        return []
    parsed = urlparse(value)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return [
            ValidationIssue(
                row_number, product_id, "compliance.regulatory_source", Severity.ERROR,
                f"{value!r} is not a valid http(s) URL.",
            )
        ]
    return []


def _validate_date(row_number: int, product_id: str, row: dict[str, str]) -> list[ValidationIssue]:
    value = row.get("compliance.last_verified", "").strip()
    if not value or is_clear_sentinel(value):
        return []
    try:
        date.fromisoformat(value)
    except ValueError:
        return [
            ValidationIssue(
                row_number, product_id, "compliance.last_verified", Severity.ERROR,
                f"{value!r} is not a valid ISO date (YYYY-MM-DD).",
            )
        ]
    return []


def _validate_regulatory_status(
    row_number: int, product_id: str, row: dict[str, str]
) -> list[ValidationIssue]:
    value = row.get("compliance.regulatory_status", "").strip()
    if not value or is_clear_sentinel(value):
        return []
    if value not in metafields_schema.REGULATORY_STATUS_CHOICES:
        choices = ", ".join(metafields_schema.REGULATORY_STATUS_CHOICES)
        return [
            ValidationIssue(
                row_number, product_id, "compliance.regulatory_status", Severity.ERROR,
                f"{value!r} is not a recognized status. Allowed values: {choices}.",
            )
        ]
    return []


_STALENESS_METADATA_COLUMNS = frozenset({"shopify_updated_at", "editable_fields_hash"})


def _find_protected_changes(
    row_number: int, row: dict[str, str], live: ProductRecord, live_row: dict[str, str]
) -> list[ProtectedFieldChange]:
    changes = []
    for field_name in READONLY_COLUMNS:
        if field_name in _STALENESS_METADATA_COLUMNS:
            continue  # staleness is tracked separately, not as a "protected change"
        csv_value = row.get(field_name, "")
        live_value = live_row.get(field_name, "")
        if csv_value.strip() and csv_value != live_value:
            changes.append(
                ProtectedFieldChange(
                    row_number, live.product_id, field_name, csv_value, live_value
                )
            )
    return changes


def _check_hard_protected_product(
    row_number: int, row: dict[str, str], live: ProductRecord
) -> list[ValidationIssue]:
    """Block any editable cell that would actually change a product in a
    hard-protected collection (e.g. "MVA & WCB Packages"). Re-submitting an
    untouched export row (every cell equal to the current value, or blank)
    is harmless and not flagged — only a cell that would produce a real
    write is an error.
    """
    collection_title = protected_collection_membership(live)
    if collection_title is None:
        return []

    live_row = live.to_csv_row()
    issues = []
    for field_name in EDITABLE_COLUMNS:
        raw = row.get(field_name, "")
        if not raw.strip():
            continue  # blank = no proposed change
        live_value = live_row.get(field_name, "")
        if is_clear_sentinel(raw):
            would_change = bool(live_value)
        else:
            would_change = raw != live_value
        if would_change:
            issues.append(
                ValidationIssue(
                    row_number, live.product_id, field_name, Severity.ERROR,
                    f"Product is in protected collection {collection_title!r} and "
                    "must not be modified by this tool. Leave this cell blank or "
                    "unedited.",
                )
            )
    return issues


def validate(
    rows: list[dict[str, str]],
    collection_map: CollectionMap,
    live_products: dict[str, ProductRecord],
) -> ValidationReport:
    issues: list[ValidationIssue] = []
    protected_changes: list[ProtectedFieldChange] = []
    stale: list[StaleProduct] = []

    issues.extend(_check_header(rows))

    seen_ids: dict[str, int] = {}
    for row_number, row in enumerate(rows, start=1):
        product_id = row.get("shopify_product_id", "").strip()
        if product_id:
            if product_id in seen_ids:
                issues.append(
                    ValidationIssue(
                        row_number, product_id, "shopify_product_id", Severity.ERROR,
                        f"Duplicate shopify_product_id (also on row {seen_ids[product_id]}).",
                    )
                )
            else:
                seen_ids[product_id] = row_number

        issues.extend(_validate_row(row_number, row, collection_map))

        if not product_id or not PRODUCT_GID_RE.match(product_id):
            continue  # can't cross-check against live data without a valid id

        live = live_products.get(product_id)
        if live is None:
            issues.append(
                ValidationIssue(
                    row_number, product_id, "shopify_product_id", Severity.ERROR,
                    "No product with this ID currently exists in Shopify "
                    "(deleted, or the ID is wrong).",
                )
            )
            continue

        live_row = live.to_csv_row()

        row_protected_changes = _find_protected_changes(row_number, row, live, live_row)
        protected_changes.extend(row_protected_changes)
        for change in row_protected_changes:
            issues.append(
                ValidationIssue(
                    row_number, product_id, change.field, Severity.ERROR,
                    f"{change.field} is a protected/read-only reference field "
                    f"(CSV has {change.csv_value!r}, live is {change.live_value!r}) — "
                    "this tool never writes to it. Restore this cell to the live "
                    "value or leave it untouched.",
                )
            )
        issues.extend(_check_hard_protected_product(row_number, row, live))

        exported_updated_at = row.get("shopify_updated_at", "").strip()
        exported_hash = row.get("editable_fields_hash", "").strip()
        updated_at_differs = bool(exported_updated_at) and exported_updated_at != live.updated_at
        hash_differs = bool(exported_hash) and exported_hash != live_row.get("editable_fields_hash", "")
        if updated_at_differs or hash_differs:
            reason = (
                "both" if updated_at_differs and hash_differs
                else "editable_fields_hash" if hash_differs
                else "updatedAt"
            )
            stale.append(
                StaleProduct(row_number, product_id, exported_updated_at, live.updated_at, reason=reason)
            )

    return ValidationReport(issues=issues, protected_field_changes=protected_changes, stale_products=stale)
