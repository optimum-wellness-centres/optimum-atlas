"""OMMC product metafield schema: definition, inspection, and creation.

All definitions here are ordinary merchant-owned metafield definitions
(created via metafieldDefinitionCreate with no app-reserved namespace), so
they stay visible and editable in Shopify Admin even if this tool is never
run again.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from enum import Enum

from catalog_admin.shopify_client import ShopifyClient

OWNER_TYPE = "PRODUCT"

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

NAMESPACES = tuple(sorted({spec.namespace for spec in OMMC_METAFIELD_SCHEMA}))


class DefinitionState(str, Enum):
    MATCH = "match"
    DIFFERS = "differs"
    MISSING = "missing"


@dataclass
class ExistingDefinition:
    id: str
    namespace: str
    key: str
    name: str
    type: str
    validations: dict[str, str]


@dataclass
class StatusRow:
    spec: MetafieldSpec
    state: DefinitionState
    existing: ExistingDefinition | None = None
    diff_notes: list[str] = field(default_factory=list)


_DEFINITIONS_QUERY = """
query OMMCMetafieldDefinitions($namespace: String!) {
  metafieldDefinitions(ownerType: PRODUCT, namespace: $namespace, first: 100) {
    nodes {
      id
      namespace
      key
      name
      type { name }
      validations { name value }
    }
  }
}
"""

_DEFINITION_CREATE_MUTATION = """
mutation OMMCCreateMetafieldDefinition($definition: MetafieldDefinitionInput!) {
  metafieldDefinitionCreate(definition: $definition) {
    createdDefinition { id namespace key }
    userErrors { field message code }
  }
}
"""


def fetch_existing_definitions(client: ShopifyClient) -> dict[str, ExistingDefinition]:
    """Fetch existing PRODUCT metafield definitions in OMMC-managed namespaces."""
    found: dict[str, ExistingDefinition] = {}
    for namespace in NAMESPACES:
        data = client.execute(_DEFINITIONS_QUERY, {"namespace": namespace})
        for node in data["metafieldDefinitions"]["nodes"]:
            existing = ExistingDefinition(
                id=node["id"],
                namespace=node["namespace"],
                key=node["key"],
                name=node["name"],
                type=node["type"]["name"],
                validations={v["name"]: v["value"] for v in node["validations"]},
            )
            found[f"{existing.namespace}.{existing.key}"] = existing
    return found


def _validation_values_equal(existing: str | None, expected: str) -> bool:
    """Compare validation values tolerant of JSON re-serialization.

    Shopify normalizes JSON-array validation values (e.g. "choices") without
    spaces after commas; comparing as raw strings would falsely flag an
    identical choice list as a conflict.
    """
    if existing == expected:
        return True
    try:
        return json.loads(existing) == json.loads(expected)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return False


def compute_status(client: ShopifyClient) -> list[StatusRow]:
    existing = fetch_existing_definitions(client)
    rows: list[StatusRow] = []
    for spec in OMMC_METAFIELD_SCHEMA:
        match = existing.get(spec.full_key)
        if match is None:
            rows.append(StatusRow(spec=spec, state=DefinitionState.MISSING))
            continue

        notes: list[str] = []
        if match.type != spec.type:
            notes.append(f"type is '{match.type}', expected '{spec.type}'")
        for vname, vvalue in spec.validations:
            existing_value = match.validations.get(vname)
            if not _validation_values_equal(existing_value, vvalue):
                notes.append(
                    f"validation '{vname}' is {existing_value!r}, expected {vvalue!r}"
                )

        state = DefinitionState.DIFFERS if notes else DefinitionState.MATCH
        rows.append(StatusRow(spec=spec, state=state, existing=match, diff_notes=notes))
    return rows


@dataclass
class CreateResult:
    spec: MetafieldSpec
    created: bool
    error: str | None = None


def create_missing_definitions(client: ShopifyClient) -> list[CreateResult]:
    """Idempotently create every MISSING definition. Definitions that exist
    with an incompatible type are left untouched and must be migrated
    explicitly — this function never alters or deletes an existing
    definition.
    """
    status = compute_status(client)
    results: list[CreateResult] = []
    for row in status:
        if row.state != DefinitionState.MISSING:
            continue
        definition_input: dict[str, object] = {
            "namespace": row.spec.namespace,
            "key": row.spec.key,
            "name": row.spec.name,
            "description": row.spec.description,
            "type": row.spec.type,
            "ownerType": OWNER_TYPE,
        }
        if row.spec.validations:
            definition_input["validations"] = [
                {"name": n, "value": v} for n, v in row.spec.validations
            ]
        if row.spec.storefront_access:
            definition_input["access"] = {"storefront": row.spec.storefront_access}

        data = client.execute(_DEFINITION_CREATE_MUTATION, {"definition": definition_input})
        payload = data["metafieldDefinitionCreate"]
        user_errors = payload["userErrors"]
        if user_errors:
            message = "; ".join(f"{e['code']}: {e['message']}" for e in user_errors)
            results.append(CreateResult(spec=row.spec, created=False, error=message))
        else:
            results.append(CreateResult(spec=row.spec, created=True))
    return results
