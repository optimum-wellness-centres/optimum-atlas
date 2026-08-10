"""LLM provider interface for future merchandising-copy generation — NOT YET WIRED UP.

Deliberately narrow: every method here produces merchandising copy
(descriptions, titles, tags, collection suggestions), never regulatory
facts. There is intentionally no method for populating `supplement.*` or
`compliance.*` metafields — those come only from
catalog_admin.enrichment.regulatory_matcher (backed by verified Health
Canada data) or direct human entry. An LLMProvider implementation must
never be given write access to those fields.

No concrete implementation is provided yet — this is the seam a future
Claude/OpenAI/etc.-backed provider plugs into once regulatory enrichment
(health_canada.py) exists, so LLM-formatted copy can cite verified source
facts instead of the LLM inventing them.
"""
from __future__ import annotations

from typing import Protocol


class LLMProvider(Protocol):
    def translate(self, text: str, source_language: str, target_language: str) -> str:
        """E.g. French supplier copy -> English."""
        ...

    def rewrite_description(self, current_description: str, source_facts: dict[str, str]) -> str:
        """Rewrite merchandising description. `source_facts` may include verified
        regulatory data for context, but the output is still merchandising
        copy — regulatory metafields are never set from this method's output.
        """
        ...

    def normalize_title(self, current_title: str, vendor: str, product_type: str) -> str:
        ...

    def suggest_tags(self, title: str, description: str, existing_tags: list[str]) -> list[str]:
        ...

    def suggest_collections(
        self, title: str, description: str, available_collection_titles: list[str]
    ) -> list[str]:
        """Must only return titles drawn from available_collection_titles —
        never invent a collection name; the importer would reject an unknown
        one anyway (see collections.CollectionMap.resolve_title).
        """
        ...
