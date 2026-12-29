"""Exercise the offline catalogue comparison and its public examples."""

from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "catalog_admin"))

from catalog_admin.collections import CollectionInfo, CollectionMap
from catalog_admin.diff import compute_diff
from catalog_admin.models import CollectionMembership, CSV_COLUMNS
from compare import compare
from catalog_admin.models import ProductRecord, VariantRef


def reference_catalogue():
    """Recreate a fixed, fictional export for repeatable comparisons."""
    labels = ["Recovery", "Mobility", "Training", "Accessories", "MVA & WCB Packages"]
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
        key = f"gid://shopify/Product/{i}"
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


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.groups, self.products = reference_catalogue()
        self.product = self.products["gid://shopify/Product/1"]
        self.row = dict.fromkeys(CSV_COLUMNS, "")
        self.row["shopify_product_id"] = self.product.product_id

    def diff(self, **fields):
        return compute_diff([self.row | fields], self.groups, self.products)

    def test_published_examples(self):
        result = compare()
        self.assertFalse(result.validation.errors)
        self.assertEqual(len(result.changed), 24)
        for change in result.changed:
            self.assertEqual([f.field for f in change.field_changes], ["description_html"])

    def test_blank_fields_preserve_values(self):
        self.assertFalse(self.diff().changed)
        self.assertFalse(self.diff().validation.errors)

    def test_protected_field(self):
        self.assertTrue(self.diff(vendor="Other").validation.errors)

    def test_reserved_collection(self):
        self.product.collections.append(CollectionMembership("reserved", "MVA & WCB Packages", True))
        self.assertTrue(self.diff(title="Updated").validation.errors)

    def test_missing_product(self):
        self.assertTrue(self.diff(shopify_product_id="gid://shopify/Product/99").validation.errors)

    def test_ambiguous_and_automated_collections(self):
        category = CollectionInfo("a", "Kits", "kits", True)
        duplicate = CollectionInfo("b", "Kits", "more-kits", True)
        auto = CollectionInfo("c", "Special", "special", False)
        self.groups = CollectionMap([category, duplicate, auto])
        for category_name in ("Kits", "Special", "Unknown"):
            self.assertTrue(self.diff(collections=category_name).validation.errors)

    def test_detect_stale_rows(self):
        result = self.diff(editable_fields_hash="old")
        self.assertTrue(result.validation.is_stale(1))

    def test_html_balance(self):
        self.assertTrue(self.diff(description_html="<b>Missing a closing tag").validation.errors)

    def test_explicit_collection_clear(self):
        result = self.diff(collections="__CLEAR__")
        self.assertFalse(result.validation.errors)
        self.assertEqual(result.changed[0].collection_change.remove, [("group-1", "Recovery")])

    def test_collection_clear_cannot_be_mixed_with_titles(self):
        result = self.diff(collections="__CLEAR__ | Recovery")
        self.assertTrue(result.validation.errors)

    def test_duplicate_product(self):
        result = compute_diff([self.row, self.row], self.groups, self.products)
        self.assertTrue(result.validation.errors_for_row(2))

    def test_reject_wrong_columns(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "edits.csv"
            path.write_text("ID,Product\n1,Unknown\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                compare(path)


if __name__ == "__main__":
    unittest.main()
