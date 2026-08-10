"""Enrichment architecture: source facts vs. generated merchandising copy.

Two kinds of enrichment feed the OMMC schema, and they must never be
blurred together:

- SOURCE FACTS (this package): regulatory data retrieved from Health
  Canada's Licensed Natural Health Products Database, matched to a specific
  product with a documented confidence basis. Only source facts are ever
  allowed to populate the `supplement.*`/`compliance.*` metafields.
- GENERATED MERCHANDISING COPY (catalog_admin.enrichment.llm_provider):
  LLM-assisted rewriting of descriptions, titles, tags, and collection
  assignment. An LLM provider is never given a path to write regulatory
  facts, certifications, allergen claims, or clinical claims — those come
  only from health_canada.py / regulatory_matcher.py or a human.

Nothing in this package is wired into export/diff/apply yet. It exists so
the CSV round-trip system built first doesn't have to be redesigned when
regulatory and LLM enrichment are added.
"""
