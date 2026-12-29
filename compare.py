"""Compare the first sentences of public product descriptions, entirely offline."""
import csv
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "tools" / "catalog_admin"))

from catalog_admin.collections import CollectionMap
from catalog_admin.diff import compute_diff, summarize
from catalog_admin.models import CSV_COLUMNS, ProductRecord

EXAMPLE = Path(__file__).parent / "examples" / "descriptions.csv"


def compare(path=EXAMPLE):
    products, proposals = {}, []
    with Path(path).open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames != ["Product", "Previous opening", "Published opening"]:
            raise ValueError("Expected a product and two opening sentences.")
        for i, row in enumerate(reader, 1):
            if None in row or not all(row.values()):
                raise ValueError(f"Invalid product on line {reader.line_num}.")
            key = f"gid://shopify/Product/{i}"
            products[key] = ProductRecord(
                product_id=key, title=row["Product"], handle=f"sample-{i:02d}", vendor="Unytii",
                description_html=row["Previous opening"], status="ACTIVE",
                product_type="", tags=[], collections=[], seo_title="", seo_description="",
                category="", variants=[], metafields={}, updated_at=""
            )
            proposals.append(dict.fromkeys(CSV_COLUMNS, "") | {
                "shopify_product_id": key, "description_html": row["Published opening"]
            })
    if not products:
        raise ValueError("No products to compare.")
    return compute_diff(proposals, CollectionMap([]), products)


if __name__ == "__main__":
    result = compare()
    report = summarize(result)
    for issue in result.validation.errors:
        print(f"Row {issue.row_number}, {issue.field} — {issue.message}")
    if report.validation_errors:
        raise SystemExit(1)
    print(f"Offline comparison of {report.products_scanned} product descriptions")
    print(f"{report.description_changes} opening sentences changed")
    print(f"{report.protected_field_changes} protected fields changed")
    for change in result.changed:
        edit = change.field_changes[0]
        print(f"\n{change.title}\n  Before     {edit.old_value}\n  Published  {edit.new_value}")
