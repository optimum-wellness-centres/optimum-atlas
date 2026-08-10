from __future__ import annotations

import pytest

from catalog_admin.collections import CollectionInfo, CollectionMap
from catalog_admin.models import CollectionMembership, ProductRecord, VariantRef


@pytest.fixture
def live_product() -> ProductRecord:
    return ProductRecord(
        product_id="gid://shopify/Product/1001",
        handle="magnesium-glycinate",
        title="Magnesium Glycinate",
        vendor="Metagenics",
        product_type="Supplement",
        status="ACTIVE",
        description_html="<p>Original description.</p>",
        tags=["magnesium", "minerals"],
        collections=[
            CollectionMembership(
                id="gid://shopify/Collection/10", title="Nutrition & Vitality", is_manual=True
            ),
            CollectionMembership(
                id="gid://shopify/Collection/99", title="Automated Bestsellers", is_manual=False
            ),
        ],
        seo_title="Magnesium Glycinate | OMMC",
        seo_description="High-absorption magnesium.",
        category="Health & Beauty > Vitamins & Supplements",
        variants=[
            VariantRef(
                id="gid://shopify/ProductVariant/2001", title="Default", sku="MAG-120", barcode="012345"
            )
        ],
        metafields={
            "supplement.npn": "",
            "supplement.recommended_use": "",
            "supplement.medicinal_ingredients": "",
            "supplement.non_medicinal_ingredients": "",
            "supplement.recommended_dose": "",
            "supplement.cautions_warnings": "",
            "supplement.allergen_information": "",
            "supplement.serving_size": "",
            "supplement.servings_per_container": "",
            "supplement.testing_certifications": "",
            "compliance.regulatory_status": "",
            "compliance.regulatory_source": "",
            "compliance.last_verified": "",
            "compliance.verification_notes": "",
        },
        updated_at="2026-08-01T12:00:00Z",
    )


@pytest.fixture
def collection_map() -> CollectionMap:
    return CollectionMap(
        [
            CollectionInfo(
                id="gid://shopify/Collection/10",
                title="Nutrition & Vitality",
                handle="nutrition-vitality",
                is_manual=True,
            ),
            CollectionInfo(
                id="gid://shopify/Collection/20",
                title="Sleep & Recovery",
                handle="sleep-recovery",
                is_manual=True,
            ),
            CollectionInfo(
                id="gid://shopify/Collection/30",
                title="Cognitive Health",
                handle="cognitive-health",
                is_manual=True,
            ),
            CollectionInfo(
                id="gid://shopify/Collection/99",
                title="Automated Bestsellers",
                handle="auto-bestsellers",
                is_manual=False,
            ),
        ]
    )


def make_row(live: ProductRecord, **overrides: str) -> dict[str, str]:
    row = live.to_csv_row()
    row.update(overrides)
    return row
