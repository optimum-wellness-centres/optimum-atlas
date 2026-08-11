"""Read paginated product data from the Shopify Admin GraphQL API.

The product query requests every OMMC metafield by its singular
`metafield(namespace, key)` field (one alias per definition) rather than a
generic metafields connection, so we always get exactly the 14 known
fields regardless of how many unrelated app metafields a product also has.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from catalog_admin import metafields as metafields_schema
from catalog_admin.models import CollectionMembership, ProductRecord, VariantRef
from catalog_admin.shopify_client import ShopifyClient

# A single product's query cost scales with these page sizes; kept modest so
# a 25-product page stays comfortably under Shopify's per-request cost cap.
VARIANTS_PER_PRODUCT = 100
COLLECTIONS_PER_PRODUCT = 100
DEFAULT_PAGE_SIZE = 25


def _metafield_alias(spec: metafields_schema.MetafieldSpec) -> str:
    return f"mf__{spec.namespace}__{spec.key}"


def _build_query() -> str:
    metafield_fields = "\n".join(
        f'    {_metafield_alias(spec)}: metafield(namespace: "{spec.namespace}", '
        f'key: "{spec.key}") {{ value }}'
        for spec in metafields_schema.OMMC_METAFIELD_SCHEMA
    )
    return f"""
query OMMCProducts($first: Int!, $after: String) {{
  products(first: $first, after: $after) {{
    edges {{
      node {{
        id
        handle
        title
        vendor
        productType
        status
        descriptionHtml
        tags
        updatedAt
        seo {{ title description }}
        category {{ fullName }}
        collections(first: {COLLECTIONS_PER_PRODUCT}) {{
          edges {{ node {{ id title ruleSet {{ appliedDisjunctively }} }} }}
        }}
        variants(first: {VARIANTS_PER_PRODUCT}) {{
          edges {{ node {{ id title sku barcode selectedOptions {{ name value }} }} }}
        }}
{metafield_fields}
      }}
    }}
    pageInfo {{ hasNextPage endCursor }}
  }}
}}
"""


_PRODUCTS_QUERY = _build_query()


def _node_to_record(node: dict[str, Any]) -> ProductRecord:
    metafields: dict[str, str] = {}
    for spec in metafields_schema.OMMC_METAFIELD_SCHEMA:
        value_obj = node.get(_metafield_alias(spec))
        metafields[spec.full_key] = value_obj["value"] if value_obj else ""

    collections = [
        CollectionMembership(
            id=edge["node"]["id"],
            title=edge["node"]["title"],
            is_manual=edge["node"]["ruleSet"] is None,
        )
        for edge in node["collections"]["edges"]
    ]
    variants = [
        VariantRef(
            id=edge["node"]["id"],
            title=edge["node"]["title"],
            sku=edge["node"]["sku"] or "",
            barcode=edge["node"]["barcode"] or "",
            options=tuple(
                (o["name"], o["value"]) for o in edge["node"].get("selectedOptions", [])
            ),
        )
        for edge in node["variants"]["edges"]
    ]
    category = node["category"]["fullName"] if node.get("category") else ""

    return ProductRecord(
        product_id=node["id"],
        handle=node["handle"],
        title=node["title"],
        vendor=node["vendor"],
        product_type=node["productType"],
        status=node["status"],
        description_html=node["descriptionHtml"] or "",
        tags=list(node["tags"]),
        collections=collections,
        seo_title=(node["seo"]["title"] or "") if node.get("seo") else "",
        seo_description=(node["seo"]["description"] or "") if node.get("seo") else "",
        category=category,
        variants=variants,
        metafields=metafields,
        updated_at=node["updatedAt"],
    )


def fetch_all_products(
    client: ShopifyClient, page_size: int = DEFAULT_PAGE_SIZE
) -> Iterator[ProductRecord]:
    for node in client.paginate(
        _PRODUCTS_QUERY, {"first": page_size}, ("products",)
    ):
        yield _node_to_record(node)


_SINGLE_PRODUCT_QUERY = f"""
query OMMCProductById($id: ID!) {{
  product(id: $id) {{
    id
    handle
    title
    vendor
    productType
    status
    descriptionHtml
    tags
    updatedAt
    seo {{ title description }}
    category {{ fullName }}
    collections(first: {COLLECTIONS_PER_PRODUCT}) {{
      edges {{ node {{ id title ruleSet {{ appliedDisjunctively }} }} }}
    }}
    variants(first: {VARIANTS_PER_PRODUCT}) {{
      edges {{ node {{ id title sku barcode selectedOptions {{ name value }} }} }}
    }}
{chr(10).join(
    f'    {_metafield_alias(spec)}: metafield(namespace: "{spec.namespace}", key: "{spec.key}") {{ value }}'
    for spec in metafields_schema.OMMC_METAFIELD_SCHEMA
)}
  }}
}}
"""


def fetch_product_by_id(client: ShopifyClient, product_id: str) -> ProductRecord | None:
    """Fetch a single product's current live state by its GraphQL ID.

    Used by diff/apply to re-check live state right before validating or
    writing, so decisions are made on fresh data rather than the export
    snapshot.
    """
    data = client.execute(_SINGLE_PRODUCT_QUERY, {"id": product_id})
    node = data.get("product")
    if node is None:
        return None
    return _node_to_record(node)
