"""Manual collection discovery and name<->ID mapping.

Collection membership is never keyed on title alone for write operations;
CollectionMap always carries the stable GID so the importer can fail safely
instead of guessing when a CSV's collection name doesn't uniquely match a
live collection.
"""
from __future__ import annotations

from dataclasses import dataclass

from catalog_admin.shopify_client import ShopifyClient

_COLLECTIONS_QUERY = """
query OMMCCollections($after: String) {
  collections(first: 100, after: $after) {
    edges {
      node {
        id
        title
        handle
        ruleSet { appliedDisjunctively }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
"""


@dataclass(frozen=True)
class CollectionInfo:
    id: str
    title: str
    handle: str
    is_manual: bool  # ruleSet is null for manual collections, present for smart/automated


class CollectionMap:
    """Live snapshot of every collection in the store, keyed for safe lookup."""

    def __init__(self, collections: list[CollectionInfo]) -> None:
        self.all = collections
        self._by_id = {c.id: c for c in collections}
        self._by_title: dict[str, list[CollectionInfo]] = {}
        for c in collections:
            self._by_title.setdefault(c.title, []).append(c)

    @property
    def manual(self) -> list[CollectionInfo]:
        return [c for c in self.all if c.is_manual]

    def by_id(self, collection_id: str) -> CollectionInfo | None:
        return self._by_id.get(collection_id)

    def resolve_title(self, title: str) -> tuple[CollectionInfo | None, str | None]:
        """Resolve a human-readable title to exactly one collection.

        Returns (collection, error). error is set (and collection is None)
        if the title matches zero or more than one collection — the caller
        must never guess in that case.
        """
        matches = self._by_title.get(title.strip(), [])
        if not matches:
            return None, f"No collection titled {title!r} exists in the store."
        if len(matches) > 1:
            ids = ", ".join(m.id for m in matches)
            return None, f"Title {title!r} matches multiple collections ({ids}); ambiguous."
        return matches[0], None


def fetch_collection_map(client: ShopifyClient) -> CollectionMap:
    collections: list[CollectionInfo] = []
    for node in client.paginate(_COLLECTIONS_QUERY, {}, ("collections",)):
        collections.append(
            CollectionInfo(
                id=node["id"],
                title=node["title"],
                handle=node["handle"],
                is_manual=node["ruleSet"] is None,
            )
        )
    return CollectionMap(collections)
