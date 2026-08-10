"""Write the live Shopify catalogue to a clean UTF-8 CSV for LLM editing."""
from __future__ import annotations

import csv
from collections.abc import Iterable
from pathlib import Path

from catalog_admin.models import CSV_COLUMNS, ProductRecord


def write_csv(products: Iterable[ProductRecord], path: Path) -> int:
    """Write products to `path`. Returns the number of rows written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for product in products:
            writer.writerow(product.to_csv_row())
            count += 1
    return count
