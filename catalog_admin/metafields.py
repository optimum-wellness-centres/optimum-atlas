"""Product fields and validation choices used by the offline comparison."""
from __future__ import annotations

import json
from dataclasses import dataclass

REGULATORY_STATUS_CHOICES = [
    "Verified - Health Canada",
    "Supplier data only",
    "Needs review",
    "Not applicable",
]


@dataclass(frozen=True)
class MetafieldSpec:
    namespace: str
    key: str
    name: str
    type: str
    description: str
    validations: tuple[tuple[str, str], ...] = ()
    storefront_access: str | None = None  # "PUBLIC_READ" or "NONE"; None = Shopify default

    @property
    def full_key(self) -> str:
        return f"{self.namespace}.{self.key}"


OMMC_METAFIELD_SCHEMA: tuple[MetafieldSpec, ...] = (
    # --- Customer-facing supplement data ---
    MetafieldSpec(
        namespace="supplement", key="npn", name="NPN", type="single_line_text_field",
        description="Canadian Natural Product Number (8 digits, no 'NPN' prefix).",
        validations=(("regex", r"^[0-9]{8}$"),),
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="recommended_use", name="Recommended Use",
        type="multi_line_text_field",
        description="Authorized/manufacturer-supported recommended use or purpose.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="medicinal_ingredients", name="Medicinal Ingredients",
        type="multi_line_text_field",
        description="Medicinal/active ingredients, including form/source and amount.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="non_medicinal_ingredients", name="Non-Medicinal Ingredients",
        type="multi_line_text_field",
        description="Non-medicinal/excipient ingredients.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="recommended_dose", name="Recommended Dose",
        type="multi_line_text_field",
        description="Recommended dosage instructions.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="cautions_warnings", name="Cautions & Warnings",
        type="multi_line_text_field",
        description="Warnings, contraindications, and adverse-reaction information.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="allergen_information", name="Allergen Information",
        type="multi_line_text_field",
        description="Verified allergen/free-from information only — never inferred.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="serving_size", name="Serving Size",
        type="single_line_text_field",
        description="E.g. '2 capsules' or '1 scoop (5 g)'.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="servings_per_container", name="Servings Per Container",
        type="single_line_text_field",
        description="Number of servings per container.",
        storefront_access="PUBLIC_READ",
    ),
    MetafieldSpec(
        namespace="supplement", key="testing_certifications", name="Testing & Certifications",
        type="multi_line_text_field",
        description="Verified manufacturer claims only (e.g. Vegan, NSF Certified) — never inferred.",
        storefront_access="PUBLIC_READ",
    ),
    # --- Internal compliance metadata (never shown on storefront) ---
    MetafieldSpec(
        namespace="compliance", key="regulatory_status", name="Regulatory Status",
        type="single_line_text_field",
        description="Internal regulatory verification status.",
        validations=(("choices", json.dumps(REGULATORY_STATUS_CHOICES)),),
        storefront_access="NONE",
    ),
    MetafieldSpec(
        namespace="compliance", key="regulatory_source", name="Regulatory Source",
        type="url",
        description="Authoritative primary source URL used to verify regulatory information.",
        storefront_access="NONE",
    ),
    MetafieldSpec(
        namespace="compliance", key="last_verified", name="Last Regulatory Verification",
        type="date",
        description="Date the regulatory information was last verified.",
        storefront_access="NONE",
    ),
    MetafieldSpec(
        namespace="compliance", key="verification_notes", name="Verification Notes",
        type="multi_line_text_field",
        description="Internal notes on product matching, discrepancies, or review needs.",
        storefront_access="NONE",
    ),
)
