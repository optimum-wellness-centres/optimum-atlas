"""Compatibility exports for the original one-off enrichment script.

The maintained source of truth now lives in
``catalog_admin.enrichment.curated`` so the normal CLI benefits from the
research and future runs do not depend on this timestamp-bound helper.
"""
from catalog_admin.enrichment.curated import AMBIGUOUS_NOTES, CURATED_NPNS

RESEARCHED_NPNS: dict[str, str] = {
    title: match.npn for title, match in CURATED_NPNS.items()
}
