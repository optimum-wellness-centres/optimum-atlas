"""Turn a ProductChangeSet into actual Shopify GraphQL mutations.

This is the only module that writes to Shopify. Every mutation here is
scoped to exactly the fields diff.py determined need to change — nothing
is ever blindly replaced (tags/collections use add/remove deltas, not
full-list overwrites).
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field

from catalog_admin.diff import ProductChangeSet
from catalog_admin.metafields import OMMC_METAFIELD_SCHEMA
from catalog_admin.shopify_client import ShopifyClient

_METAFIELD_TYPES = {spec.full_key: spec.type for spec in OMMC_METAFIELD_SCHEMA}

_PRODUCT_UPDATE_MUTATION = """
mutation OMMCProductUpdate($product: ProductUpdateInput!) {
  productUpdate(product: $product) {
    product { id }
    userErrors { field message }
  }
}
"""

_TAGS_ADD_MUTATION = """
mutation OMMCTagsAdd($id: ID!, $tags: [String!]!) {
  tagsAdd(id: $id, tags: $tags) {
    node { id }
    userErrors { field message }
  }
}
"""

_TAGS_REMOVE_MUTATION = """
mutation OMMCTagsRemove($id: ID!, $tags: [String!]!) {
  tagsRemove(id: $id, tags: $tags) {
    node { id }
    userErrors { field message }
  }
}
"""

_METAFIELDS_SET_MUTATION = """
mutation OMMCMetafieldsSet($metafields: [MetafieldsSetInput!]!) {
  metafieldsSet(metafields: $metafields) {
    metafields { id namespace key }
    userErrors { field message code }
  }
}
"""

_METAFIELDS_DELETE_MUTATION = """
mutation OMMCMetafieldsDelete($metafields: [MetafieldIdentifierInput!]!) {
  metafieldsDelete(metafields: $metafields) {
    deletedMetafields { key namespace ownerId }
    userErrors { field message }
  }
}
"""

# NOTE: collectionAddProducts/collectionRemoveProducts are deprecated by
# Shopify in favour of collectionUpdate's composable "sources" model
# (sourcesToUpdate[].condition.inclusion.selectionsToAdd/selectionsToRemove),
# introduced alongside API 2026-07. They remain present and functional in
# 2026-07 and have a simple, stable, well-documented shape, whereas the
# replacement's exact schema could not be confirmed with full confidence
# from documentation alone. Given the cost of a wrong guess against a
# production catalog, we deliberately use the legacy mutations for now.
# Revisit before Shopify sets a removal date for them.
_COLLECTION_ADD_PRODUCTS_MUTATION = """
mutation OMMCCollectionAddProducts($id: ID!, $productIds: [ID!]!) {
  collectionAddProducts(id: $id, productIds: $productIds) {
    collection { id }
    userErrors { field message }
  }
}
"""

_COLLECTION_REMOVE_PRODUCTS_MUTATION = """
mutation OMMCCollectionRemoveProducts($id: ID!, $productIds: [ID!]!) {
  collectionRemoveProducts(id: $id, productIds: $productIds) {
    job { id done }
    userErrors { field message }
  }
}
"""

_JOB_QUERY = """
query OMMCJobStatus($id: ID!) {
  job(id: $id) { id done }
}
"""

JOB_POLL_INTERVAL_SECONDS = 1.0
JOB_POLL_TIMEOUT_SECONDS = 30.0


@dataclass
class MutationResult:
    product_id: str
    mutation: str
    success: bool
    errors: list[str] = field(default_factory=list)


def _wait_for_job(client: ShopifyClient, job_id: str) -> bool:
    deadline = time.monotonic() + JOB_POLL_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        data = client.execute(_JOB_QUERY, {"id": job_id})
        if data["job"]["done"]:
            return True
        time.sleep(JOB_POLL_INTERVAL_SECONDS)
    return False


def apply_changeset(client: ShopifyClient, changeset: ProductChangeSet) -> list[MutationResult]:
    """Execute every mutation implied by a single product's ChangeSet.

    Continues past individual mutation failures so one bad mutation (e.g. a
    rejected collection add) doesn't prevent unrelated mutations for the
    same product from being attempted — every outcome is reported, none are
    silently dropped.
    """
    results: list[MutationResult] = []
    product_id = changeset.product_id

    if changeset.field_changes:
        product_input: dict[str, object] = {"id": product_id}
        seo_input: dict[str, str] = {}
        for fc in changeset.field_changes:
            if fc.field == "title":
                product_input["title"] = fc.new_value
            elif fc.field == "product_type":
                product_input["productType"] = fc.new_value
            elif fc.field == "description_html":
                product_input["descriptionHtml"] = fc.new_value
            elif fc.field == "seo_title":
                seo_input["title"] = fc.new_value
            elif fc.field == "seo_description":
                seo_input["description"] = fc.new_value
        if seo_input:
            product_input["seo"] = seo_input
        data = client.execute(_PRODUCT_UPDATE_MUTATION, {"product": product_input})
        errors = data["productUpdate"]["userErrors"]
        results.append(
            MutationResult(
                product_id, "productUpdate", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    if changeset.tag_change.add:
        data = client.execute(
            _TAGS_ADD_MUTATION, {"id": product_id, "tags": changeset.tag_change.add}
        )
        errors = data["tagsAdd"]["userErrors"]
        results.append(
            MutationResult(
                product_id, "tagsAdd", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    if changeset.tag_change.remove:
        data = client.execute(
            _TAGS_REMOVE_MUTATION, {"id": product_id, "tags": changeset.tag_change.remove}
        )
        errors = data["tagsRemove"]["userErrors"]
        results.append(
            MutationResult(
                product_id, "tagsRemove", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    set_changes = [mc for mc in changeset.metafield_changes if mc.action == "set"]
    if set_changes:
        metafields_input = [
            {
                "ownerId": product_id,
                "namespace": mc.full_key.split(".", 1)[0],
                "key": mc.full_key.split(".", 1)[1],
                "type": _METAFIELD_TYPES[mc.full_key],
                "value": mc.new_value,
            }
            for mc in set_changes
        ]
        data = client.execute(_METAFIELDS_SET_MUTATION, {"metafields": metafields_input})
        errors = data["metafieldsSet"]["userErrors"]
        results.append(
            MutationResult(
                product_id, "metafieldsSet", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    clear_changes = [mc for mc in changeset.metafield_changes if mc.action == "clear"]
    if clear_changes:
        identifiers = [
            {
                "ownerId": product_id,
                "namespace": mc.full_key.split(".", 1)[0],
                "key": mc.full_key.split(".", 1)[1],
            }
            for mc in clear_changes
        ]
        data = client.execute(_METAFIELDS_DELETE_MUTATION, {"metafields": identifiers})
        errors = data["metafieldsDelete"]["userErrors"]
        results.append(
            MutationResult(
                product_id, "metafieldsDelete", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    for collection_id, title in changeset.collection_change.add:
        data = client.execute(
            _COLLECTION_ADD_PRODUCTS_MUTATION, {"id": collection_id, "productIds": [product_id]}
        )
        errors = data["collectionAddProducts"]["userErrors"]
        results.append(
            MutationResult(
                product_id, f"collectionAddProducts:{title}", success=not errors,
                errors=[f"{e['field']}: {e['message']}" for e in errors],
            )
        )

    for collection_id, title in changeset.collection_change.remove:
        data = client.execute(
            _COLLECTION_REMOVE_PRODUCTS_MUTATION, {"id": collection_id, "productIds": [product_id]}
        )
        payload = data["collectionRemoveProducts"]
        user_errors = payload["userErrors"]
        success = not user_errors
        error_messages = [f"{e['field']}: {e['message']}" for e in user_errors]

        if success and payload.get("job") and not payload["job"]["done"]:
            success = _wait_for_job(client, payload["job"]["id"])
            if not success:
                error_messages = ["Timed out waiting for Shopify to confirm collection removal."]

        results.append(
            MutationResult(
                product_id, f"collectionRemoveProducts:{title}", success=success, errors=error_messages
            )
        )

    return results
