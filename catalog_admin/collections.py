"""Match collection titles to a single item in the supplied snapshot."""
from __future__ import annotations

from dataclasses import dataclass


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
