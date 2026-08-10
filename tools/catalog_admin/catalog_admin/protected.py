"""Store-specific hard exclusions, on top of the general protected-field rules.

Unlike EDITABLE_COLUMNS/READONLY_COLUMNS in models.py (which govern which
*fields* this tool may ever write), this governs which *products* it may
touch at all, regardless of field. Membership is checked against live
collection data at validation time, so a product added to a protected
collection later is automatically covered without a code change.
"""
from __future__ import annotations

from catalog_admin.models import ProductRecord

# MVA & WCB Packages: insurance-billing package products (motor vehicle
# accident / Workers' Compensation Board). Per explicit owner instruction,
# these must never be modified by this tool — title, description, tags,
# collections, or metafields — regardless of what an edited CSV requests.
PROTECTED_COLLECTION_TITLES: frozenset[str] = frozenset({"MVA & WCB Packages"})


def protected_collection_membership(product: ProductRecord) -> str | None:
    """Return the protected collection title this product belongs to, if any."""
    for membership in product.collections:
        if membership.title in PROTECTED_COLLECTION_TITLES:
            return membership.title
    return None
