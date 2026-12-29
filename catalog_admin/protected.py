"""Reserve a sample collection for products that cannot be edited in bulk."""
from __future__ import annotations

from catalog_admin.models import ProductRecord

PROTECTED_COLLECTION_TITLES: frozenset[str] = frozenset({"Reserved kits"})


def protected_collection_membership(product: ProductRecord) -> str | None:
    """Return the protected collection title this product belongs to, if any."""
    for membership in product.collections:
        if membership.title in PROTECTED_COLLECTION_TITLES:
            return membership.title
    return None
