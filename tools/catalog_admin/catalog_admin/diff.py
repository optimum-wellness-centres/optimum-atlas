"""Compute the exact, minimal set of changes an edited CSV implies.

Every function here is pure/read-only: given CSV rows plus a snapshot of
live Shopify state (already fetched by the caller), it produces a
ChangeSet per product describing precisely what would be written — nothing
more. importer.py is the only module that turns a ChangeSet into an actual
Shopify mutation.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from catalog_admin import metafields as metafields_schema
from catalog_admin.collections import CollectionMap
from catalog_admin.models import (
    ProductRecord,
    is_clear_sentinel,
    parse_collection_titles,
    parse_tags,
)
from catalog_admin.validators import ValidationReport, validate

PLAIN_FIELD_COLUMNS: tuple[tuple[str, str], ...] = (
    ("title", "title"),
    ("product_type", "product_type"),
    ("description_html", "description_html"),
    ("seo_title", "seo_title"),
    ("seo_description", "seo_description"),
)


@dataclass
class FieldChange:
    field: str
    old_value: str
    new_value: str


@dataclass
class TagChange:
    add: list[str] = field(default_factory=list)
    remove: list[str] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.add or self.remove)


@dataclass
class CollectionChange:
    add: list[tuple[str, str]] = field(default_factory=list)  # (id, title)
    remove: list[tuple[str, str]] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(self.add or self.remove)


@dataclass
class MetafieldChange:
    full_key: str
    action: str  # "set" | "clear"
    old_value: str
    new_value: str


@dataclass
class ProductChangeSet:
    row_number: int
    product_id: str
    title: str  # live title, for human-readable reporting
    field_changes: list[FieldChange] = field(default_factory=list)
    tag_change: TagChange = field(default_factory=TagChange)
    collection_change: CollectionChange = field(default_factory=CollectionChange)
    metafield_changes: list[MetafieldChange] = field(default_factory=list)

    @property
    def has_changes(self) -> bool:
        return bool(
            self.field_changes
            or self.tag_change.has_changes
            or self.collection_change.has_changes
            or self.metafield_changes
        )


@dataclass
class DiffResult:
    validation: ValidationReport
    changes: list[ProductChangeSet]
    products_scanned: int

    @property
    def changed(self) -> list[ProductChangeSet]:
        return [c for c in self.changes if c.has_changes]


def _diff_plain_fields(row: dict[str, str], live: ProductRecord) -> list[FieldChange]:
    changes = []
    for csv_col, live_attr in PLAIN_FIELD_COLUMNS:
        raw = row.get(csv_col, "")
        if not raw.strip():
            continue  # blank = leave unchanged
        new_value = "" if is_clear_sentinel(raw) else raw
        old_value = getattr(live, live_attr)
        if new_value != old_value:
            changes.append(FieldChange(field=csv_col, old_value=old_value, new_value=new_value))
    return changes


def _diff_tags(row: dict[str, str], live: ProductRecord) -> TagChange:
    raw = row.get("tags", "")
    if not raw.strip():
        return TagChange()
    desired = set() if is_clear_sentinel(raw) else set(parse_tags(raw))
    current = set(live.tags)
    return TagChange(add=sorted(desired - current), remove=sorted(current - desired))


def _diff_collections(
    row: dict[str, str], live: ProductRecord, collection_map: CollectionMap
) -> CollectionChange:
    raw = row.get("collections", "")
    if not raw.strip():
        return CollectionChange()

    current = {c.id: c.title for c in live.manual_collections}

    if is_clear_sentinel(raw):
        desired_ids: dict[str, str] = {}
    else:
        desired_ids = {}
        for title in parse_collection_titles(raw):
            resolved, error = collection_map.resolve_title(title)
            if error or resolved is None or not resolved.is_manual:
                continue  # unresolvable/non-manual titles are surfaced by validators, not here
            desired_ids[resolved.id] = resolved.title

    add = [(cid, title) for cid, title in desired_ids.items() if cid not in current]
    remove = [(cid, title) for cid, title in current.items() if cid not in desired_ids]
    return CollectionChange(add=add, remove=remove)


def _diff_metafields(row: dict[str, str], live: ProductRecord) -> list[MetafieldChange]:
    changes = []
    for spec in metafields_schema.OMMC_METAFIELD_SCHEMA:
        raw = row.get(spec.full_key, "")
        if not raw.strip():
            continue  # blank = leave unchanged
        old_value = live.metafields.get(spec.full_key, "")
        if is_clear_sentinel(raw):
            if old_value:
                changes.append(
                    MetafieldChange(spec.full_key, action="clear", old_value=old_value, new_value="")
                )
        elif raw != old_value:
            changes.append(
                MetafieldChange(spec.full_key, action="set", old_value=old_value, new_value=raw)
            )
    return changes


def compute_diff(
    rows: list[dict[str, str]],
    collection_map: CollectionMap,
    live_products: dict[str, ProductRecord],
) -> DiffResult:
    validation = validate(rows, collection_map, live_products)

    changes: list[ProductChangeSet] = []
    for row_number, row in enumerate(rows, start=1):
        product_id = row.get("shopify_product_id", "").strip()
        live = live_products.get(product_id)
        if live is None:
            continue  # unresolvable rows are reported via validation, not diffed

        changeset = ProductChangeSet(
            row_number=row_number,
            product_id=product_id,
            title=live.title,
            field_changes=_diff_plain_fields(row, live),
            tag_change=_diff_tags(row, live),
            collection_change=_diff_collections(row, live, collection_map),
            metafield_changes=_diff_metafields(row, live),
        )
        changes.append(changeset)

    return DiffResult(validation=validation, changes=changes, products_scanned=len(rows))


@dataclass
class DiffSummary:
    products_scanned: int
    products_changed: int
    title_changes: int
    description_changes: int
    product_type_changes: int
    seo_changes: int
    tag_additions: int
    tag_removals: int
    metafield_changes: int
    collection_additions: int
    collection_removals: int
    protected_field_changes: int
    validation_errors: int
    stale_products: int


def summarize(result: DiffResult) -> DiffSummary:
    changed = result.changed

    def count_field(name: str) -> int:
        return sum(1 for c in changed if any(fc.field == name for fc in c.field_changes))

    seo_changed = sum(
        1
        for c in changed
        if any(fc.field in ("seo_title", "seo_description") for fc in c.field_changes)
    )

    return DiffSummary(
        products_scanned=result.products_scanned,
        products_changed=len(changed),
        title_changes=count_field("title"),
        description_changes=count_field("description_html"),
        product_type_changes=count_field("product_type"),
        seo_changes=seo_changed,
        tag_additions=sum(len(c.tag_change.add) for c in changed),
        tag_removals=sum(len(c.tag_change.remove) for c in changed),
        metafield_changes=sum(len(c.metafield_changes) for c in changed),
        collection_additions=sum(len(c.collection_change.add) for c in changed),
        collection_removals=sum(len(c.collection_change.remove) for c in changed),
        protected_field_changes=len(result.validation.protected_field_changes),
        validation_errors=len(result.validation.errors),
        stale_products=len(result.validation.stale_products),
    )


def render_summary(summary: DiffSummary) -> str:
    lines = [
        f"{summary.products_scanned} products scanned",
        "",
        f"Products changed: {summary.products_changed}",
        "",
        f"Title changes: {summary.title_changes}",
        f"Product type changes: {summary.product_type_changes}",
        f"Description changes: {summary.description_changes}",
        f"SEO changes: {summary.seo_changes}",
        f"Tag additions: {summary.tag_additions}",
        f"Tag removals: {summary.tag_removals}",
        f"Metafield changes: {summary.metafield_changes}",
        f"Collection additions: {summary.collection_additions}",
        f"Collection removals: {summary.collection_removals}",
        "",
        f"Protected-field changes detected: {summary.protected_field_changes}",
        f"Stale products (changed on Shopify since export): {summary.stale_products}",
        f"Validation errors: {summary.validation_errors}",
    ]
    return "\n".join(lines)


def render_product_detail(changeset: ProductChangeSet) -> str:
    lines = [changeset.title, "-" * len(changeset.title)]
    for fc in changeset.field_changes:
        if fc.field == "description_html":
            lines.append("Description:")
            lines.append("  CHANGED")
        else:
            lines.append(f"{fc.field}:")
            lines.append(f"  {fc.old_value or '(empty)'} -> {fc.new_value or '(empty)'}")
    for mc in changeset.metafield_changes:
        lines.append(f"{mc.full_key}:")
        if mc.action == "clear":
            lines.append(f"  {mc.old_value or '(empty)'} -> CLEARED")
        else:
            lines.append(f"  {mc.old_value or '(empty)'} -> {mc.new_value}")
    if changeset.tag_change.has_changes:
        lines.append("Tags:")
        for t in changeset.tag_change.add:
            lines.append(f"  + {t}")
        for t in changeset.tag_change.remove:
            lines.append(f"  - {t}")
    if changeset.collection_change.has_changes:
        lines.append("Collections:")
        for _, title in changeset.collection_change.add:
            lines.append(f"  + {title}")
        for _, title in changeset.collection_change.remove:
            lines.append(f"  - {title}")
    return "\n".join(lines)


def render_detail_report(result: DiffResult) -> str:
    sections = [render_summary(summarize(result)), "", "=" * 40, ""]
    for changeset in result.changed:
        sections.append(render_product_detail(changeset))
        sections.append("")

    if result.validation.issues:
        sections.append("=" * 40)
        sections.append("VALIDATION ISSUES")
        sections.append("")
        for issue in result.validation.issues:
            sections.append(
                f"[{issue.severity.value.upper()}] row {issue.row_number} "
                f"({issue.product_id or 'n/a'}) {issue.field}: {issue.message}"
            )
        sections.append("")

    if result.validation.protected_field_changes:
        sections.append("=" * 40)
        sections.append("PROTECTED-FIELD CHANGES DETECTED (not applied)")
        sections.append("")
        for pc in result.validation.protected_field_changes:
            sections.append(
                f"row {pc.row_number} ({pc.product_id}) {pc.field}: "
                f"CSV has {pc.csv_value!r}, live is {pc.live_value!r}"
            )
        sections.append("")

    if result.validation.stale_products:
        sections.append("=" * 40)
        sections.append("STALE PRODUCTS (changed on Shopify since export)")
        sections.append("")
        for sp in result.validation.stale_products:
            sections.append(
                f"row {sp.row_number} ({sp.product_id}): detected via {sp.reason} — "
                f"exported updatedAt {sp.exported_updated_at}, live updatedAt {sp.live_updated_at}"
            )

    return "\n".join(sections)
