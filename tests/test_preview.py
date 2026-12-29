"""Exercise the offline catalogue comparison and its public examples."""

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from catalog_admin.collections import CollectionInfo, CollectionMap
from catalog_admin.diff import compute_diff
from catalog_admin.models import CollectionMembership, CSV_COLUMNS
from preview import compare, reference_catalogue, render, report


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.groups, self.products = reference_catalogue()
        self.product = self.products["sample-01"]
        self.row = dict.fromkeys(CSV_COLUMNS, "")
        self.row["shopify_product_id"] = self.product.product_id

    def diff(self, **fields):
        return compute_diff([self.row | fields], self.groups, self.products)

    def test_sample(self):
        products, changes, holds, warnings = report(*compare())
        self.assertEqual(len(products), 5)
        self.assertEqual(len(changes), 5)
        self.assertEqual(len(holds), 2)
        self.assertEqual(warnings, [])
        self.assertEqual({r[0] for r in changes}, {"Foam Roller", "Loop Bands"})
        self.assertEqual({r[1] for r in holds}, {"Protected SKU", "Newer version available"})
        self.assertEqual(products[-1][-1], "No change")

    def test_blank_fields_preserve_values(self):
        self.assertFalse(self.diff().changed)
        self.assertFalse(self.diff().validation.errors)

    def test_protected_field(self):
        self.assertTrue(self.diff(vendor="Other").validation.errors)

    def test_reserved_collection(self):
        self.product.collections.append(CollectionMembership("reserved", "Reserved kits", True))
        self.assertTrue(self.diff(title="Updated").validation.errors)

    def test_missing_product(self):
        self.assertTrue(self.diff(shopify_product_id="sample-99").validation.errors)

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

    def test_duplicate_product(self):
        result = compute_diff([self.row, self.row], self.groups, self.products)
        self.assertTrue(result.validation.errors_for_row(2))

    def test_report_escapes_input(self):
        with TemporaryDirectory() as tmp:
            path = Path(tmp) / "edits.csv"
            path.write_text("shopify_product_id,title\nsample-01,<b>Foam Roller</b>\n", encoding="utf-8")
            page = render(path)
            self.assertIn("&lt;b&gt;Foam Roller&lt;/b&gt;", page)
            self.assertNotIn("<b>Foam Roller</b>", page)


if __name__ == "__main__":
    unittest.main()
