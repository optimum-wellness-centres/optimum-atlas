"""Data shapes for regulatory source facts and match results.

A RegulatoryRecord is always a claim about what Health Canada's database
says, not a claim about what's true of a specific Shopify product — that
link is made explicitly (and skeptically) by regulatory_matcher.py.
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True)
class RegulatoryRecord:
    """One licensed product record as retrieved from Health Canada's NHP database."""

    npn: str
    product_name: str
    licence_holder: str
    medicinal_ingredients: str
    non_medicinal_ingredients: str
    recommended_use: str
    recommended_dose: str
    cautions_warnings: str
    source_url: str
    retrieved_at: str


@dataclass(frozen=True)
class MatchCandidate:
    record: RegulatoryRecord
    confidence: float  # 0.0-1.0
    match_basis: tuple[str, ...]  # e.g. ("npn_exact",) or ("brand_match", "name_fuzzy")


@dataclass
class MatchResult:
    """The outcome of trying to link one Shopify product to a Health Canada record.

    `status` is always one of metafields.REGULATORY_STATUS_CHOICES.
    matched_record is populated only for "Verified - Health Canada"; every
    other status leaves it None so nothing downstream can accidentally treat
    an unverified guess as authoritative.
    """

    product_id: str
    status: str
    matched_record: RegulatoryRecord | None
    candidates: tuple[MatchCandidate, ...] = field(default_factory=tuple)
    notes: str = ""
