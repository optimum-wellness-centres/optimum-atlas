"""Build a read-only HTML review from a sample CSV using the Atlas engine."""

from __future__ import annotations

import csv
import sys
from html import escape
from pathlib import Path

from catalog_admin.collections import CollectionInfo, CollectionMap
from catalog_admin.diff import compute_diff
from catalog_admin.models import CSV_COLUMNS, CollectionMembership, ProductRecord, VariantRef

ROOT = Path(__file__).resolve().parent
DEFAULT_CSV = ROOT / "examples/edits.csv"


def reference_catalogue():
    """Recreate a fixed, fictional export for repeatable comparisons."""
    labels = ["Recovery", "Mobility", "Training", "Accessories", "Reserved kits"]
    groups = {
        label: CollectionInfo(f"group-{i}", label, label.lower().replace(" ", "-"), True)
        for i, label in enumerate(labels, 1)
    }
    products = {}
    for i, (title, category) in enumerate(
        [
            ("Foam Roller", "Recovery"),
            ("Loop Bands", "Training"),
            ("Massage Ball", "Recovery"),
            ("Yoga Mat", "Training"),
            ("Cotton Strap", "Accessories"),
        ],
        start=1,
    ):
        key = f"sample-{i:02d}"
        products[key] = ProductRecord(
            product_id=key,
            handle=title.lower().replace(" ", "-"),
            title=title,
            vendor="Sample Goods",
            product_type=category,
            status="ACTIVE",
            description_html="",
            tags=[category.lower()],
            collections=[CollectionMembership(groups[category].id, category, True)],
            seo_title=title,
            seo_description="",
            category=category,
            variants=[VariantRef(f"item-{i}", "Standard", f"SAMPLE-{i:02d}", "")],
            metafields={},
            updated_at="2026-01-15T09:00:00Z",
        )
    return CollectionMap(list(groups.values())), products


def compare(path=DEFAULT_CSV):
    groups, products = reference_catalogue()
    with Path(path).open(newline="", encoding="utf-8-sig") as source:
        reader = csv.DictReader(source)
        fields = reader.fieldnames or []
        if "shopify_product_id" not in fields or set(fields).difference(CSV_COLUMNS):
            raise ValueError("Use the sample ID column and only known catalogue fields.")
        if len(set(fields)) != len(fields):
            raise ValueError("Column names must be unique.")
        rows = []
        for row in reader:
            if None in row or None in row.values():
                raise ValueError(f"Wrong number of cells on CSV line {reader.line_num}.")
            rows.append({key: row.get(key, "") for key in CSV_COLUMNS})
    return products, rows, compute_diff(rows, groups, products)


def table(headers, rows):
    headings = "".join(f"<th scope='col'>{escape(x)}</th>" for x in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape(x)}</td>" for x in row) + "</tr>"
        for row in rows
    )
    if not body:
        body = f"<tr><td colspan='{len(headers)}'>No rows to show.</td></tr>"
    return f"<table><thead><tr>{headings}</tr></thead><tbody>{body}</tbody></table>"


def display(field):
    return {"seo_title": "Search title", "seo_description": "Search description",
            "description_html": "Description", "sku_reference": "SKU"}.get(
        field, field.replace("_", " ").capitalize()
    )


def report(products, rows, result):
    catalogue, edits, blockers, warnings = [], [], [], []
    by_row = {change.row_number: change for change in result.changes}
    for number, row in enumerate(rows, 1):
        key = row["shopify_product_id"].strip()
        current = products.get(key)
        label = current.title if current else f"Row {number}"
        change = by_row.get(number)
        checks = result.validation
        issues = checks.errors_for_row(number)
        stale = checks.is_stale(number)
        held = bool(issues or stale)
        status = "On hold" if held else "Proposed edit" if change and change.has_changes else "No change"
        catalogue.append([label, current.category if current else "Unknown", status])
        if stale:
            blockers.append([label, "Newer version available", "Refresh the export and compare again."])
        for issue in issues:
            if issue.field == "sku_reference":
                blockers.append([label, "Protected SKU", "Remove the SKU edit. This field is read-only."])
            else:
                blockers.append([label, display(issue.field), issue.message])
        if held or not change:
            continue
        for field in [*change.field_changes, *change.metafield_changes]:
            name = field.field if hasattr(field, "field") else field.full_key
            edits.append([label, display(name), field.old_value or "Empty", field.new_value or "Clear"])
        for field, before, after in [
            ("Tags", sorted(current.tags), sorted((set(current.tags) - set(change.tag_change.remove)) |
                                                 set(change.tag_change.add))),
            ("Collections", sorted(c.title for c in current.manual_collections),
             sorted(({c.title for c in current.manual_collections} -
                    {title for _, title in change.collection_change.remove}) |
                    {title for _, title in change.collection_change.add})),
        ]:
            if before != after:
                edits.append([label, field, ", ".join(before) or "Empty", ", ".join(after) or "Clear"])
    for warning in result.validation.warnings:
        warnings.append([f"Row {warning.row_number}", display(warning.field), warning.message])
    return catalogue, edits, blockers, warnings


def render(path=DEFAULT_CSV):
    products, rows, result = compare(path)
    catalogue, edits, blockers, warnings = report(products, rows, result)
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    data = {
        "catalogue": table(["Product", "Category", "Result"], catalogue),
        "proposals": table(["Product", "Field", "Current", "Proposed"], edits),
        "checks": table(["Product", "Reason", "Next step"], blockers),
        "warnings": ("<h3>Advisories</h3>" + table(["Row", "Field", "Note"], warnings)) if warnings else "",
        "count": str(len(catalogue)),
        "changes": str(sum(x[-1] == "Proposed edit" for x in catalogue)),
        "blocked": str(sum(x[-1] == "On hold" for x in catalogue)),
    }
    import re
    return re.sub(r"\{\{(\w+)\}\}", lambda match: data[match[1]], template)


if __name__ == "__main__":
    output = ROOT / "preview.html"
    output.write_text(render(Path(sys.argv[1]) if len(sys.argv) > 1 else DEFAULT_CSV), encoding="utf-8")
    print("Open preview.html to review the results.")
