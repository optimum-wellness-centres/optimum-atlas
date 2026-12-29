"""Plan a Shopify Collective shipping migration. Use --commit to apply it after a backup."""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient
from catalog_admin.local_settings import setting, shopify_id


COLLECTIVE_PROFILE_ID = shopify_id("DeliveryProfile", "collective_shipping_delivery_profile_01")
GENERAL_PROFILE_ID = shopify_id("DeliveryProfile", "collective_shipping_delivery_profile_02")
PROFILE_PREFIX = setting("shipping_profile_prefix")
OUTPUT_DIR = Path(__file__).resolve().parent / "output"

SUPPLIERS: dict[str, dict[str, str]] = setting("shipping_suppliers")
EXPECTED_VARIANTS = int(setting("shipping_expected_variants"))
if EXPECTED_VARIANTS <= 0 or not isinstance(SUPPLIERS, dict):
    raise ValueError("Check the approved shipping plan in atlas.local.json")
for vendor, details in SUPPLIERS.items():
    if not all(isinstance(details.get(k), str) and details[k].strip()
               for k in ("location", "profile", "rate")):
        raise ValueError(f"Missing shipping settings for {vendor}")
    if not details["profile"].startswith(PROFILE_PREFIX):
        raise ValueError(f"Unexpected shipping profile prefix for {vendor}")


SCOPES_QUERY = """
query ShippingScopes {
  currentAppInstallation { accessScopes { handle } }
}
"""

PROFILES_QUERY = """
query ShippingProfiles {
  deliveryProfiles(first: 50) {
    nodes {
      id name default originLocationCount locationsWithoutRatesCount
      productVariantsCount { count }
      profileLocationGroups {
        locationGroup {
          id
          locations(first: 100) {
            nodes { id name isActive fulfillsOnlineOrders }
          }
        }
        locationGroupZones(first: 20) {
          nodes {
            zone {
              id name
              countries {
                code { countryCode }
                provinces { code name }
              }
            }
            methodDefinitions(first: 20) {
              nodes {
                id name active description
                rateProvider {
                  __typename
                  ... on DeliveryRateDefinition {
                    id price { amount currencyCode }
                  }
                  ... on DeliveryParticipant {
                    id fixedFee { amount currencyCode }
                    percentageOfRateFee
                    carrierService { id name }
                  }
                }
              }
            }
          }
        }
      }
    }
  }
}
"""

LOCATIONS_QUERY = """
query ShippingLocations {
  locations(first: 100, includeLegacy: true) {
    nodes {
      id name isActive fulfillsOnlineOrders
      address { city province country countryCode }
      fulfillmentService { id serviceName type }
    }
  }
}
"""

PROFILE_ITEMS_QUERY = """
query ShippingProfileItems($id: ID!, $after: String) {
  deliveryProfile(id: $id) {
    id name
    profileItems(first: 100, after: $after) {
      edges {
        cursor
        node {
          product { id title handle vendor status onlineStoreUrl }
          variants(first: 100) {
            nodes { id title }
          }
        }
      }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""

CREATE_PROFILE_MUTATION = """
mutation CreateShippingProfile($profile: DeliveryProfileInput!) {
  deliveryProfileCreate(profile: $profile) {
    profile {
      id name default originLocationCount locationsWithoutRatesCount
      productVariantsCount { count }
      profileLocationGroups {
        locationGroup {
          id
          locations(first: 20) { nodes { id name } }
        }
        locationGroupZones(first: 10) {
          nodes {
            zone { id name countries { code { countryCode } } }
            methodDefinitions(first: 10) {
              nodes {
                id name active
                rateProvider {
                  __typename
                  ... on DeliveryRateDefinition {
                    id price { amount currencyCode }
                  }
                }
              }
            }
          }
        }
      }
    }
    userErrors { field message }
  }
}
"""


def fetch_profile_items(client: ShopifyClient, profile_id: str) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    after: str | None = None
    while True:
        payload = client.execute(PROFILE_ITEMS_QUERY, {"id": profile_id, "after": after})
        profile = payload.get("deliveryProfile")
        if not profile:
            raise RuntimeError(f"Delivery profile not found: {profile_id}")
        connection = profile["profileItems"]
        items.extend(edge["node"] for edge in connection["edges"])
        if not connection["pageInfo"]["hasNextPage"]:
            return items
        after = connection["pageInfo"]["endCursor"]


def build_state(client: ShopifyClient) -> dict[str, Any]:
    scopes = {
        row["handle"]
        for row in client.execute(SCOPES_QUERY)["currentAppInstallation"]["accessScopes"]
    }
    missing_scopes = {"read_shipping", "write_shipping", "read_locations"} - scopes
    if missing_scopes:
        raise RuntimeError(f"Missing required scope(s): {', '.join(sorted(missing_scopes))}")

    profiles = client.execute(PROFILES_QUERY)["deliveryProfiles"]["nodes"]
    by_name = {profile["name"]: profile for profile in profiles}
    duplicates = [name for name in by_name if name.startswith(PROFILE_PREFIX)]
    if duplicates:
        raise RuntimeError(
            "Refusing to create duplicate managed profiles; already present: "
            + ", ".join(sorted(duplicates))
        )

    profiles_by_id = {profile["id"]: profile for profile in profiles}
    if GENERAL_PROFILE_ID not in profiles_by_id:
        raise RuntimeError("Expected General profile is missing or has changed ID")
    if COLLECTIVE_PROFILE_ID not in profiles_by_id:
        raise RuntimeError("Expected Shopify Collective profile is missing or has changed ID")

    locations = client.execute(LOCATIONS_QUERY)["locations"]["nodes"]
    locations_by_name = {location["name"]: location for location in locations}
    missing_locations = [
        spec["location"]
        for spec in SUPPLIERS.values()
        if spec["location"] not in locations_by_name
    ]
    if missing_locations:
        raise RuntimeError("Missing expected supplier location(s): " + ", ".join(missing_locations))

    items = fetch_profile_items(client, COLLECTIVE_PROFILE_ID)
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for item in items:
        grouped[item["product"]["vendor"]].append(item)

    unexpected = set(grouped) - set(SUPPLIERS)
    missing_vendors = set(SUPPLIERS) - set(grouped)
    if unexpected or missing_vendors:
        raise RuntimeError(
            "Collective supplier mapping changed. "
            f"Unexpected vendors: {sorted(unexpected)}; missing vendors: {sorted(missing_vendors)}"
        )

    plan = []
    for vendor, spec in SUPPLIERS.items():
        supplier_items = grouped[vendor]
        variant_ids = [
            variant["id"]
            for item in supplier_items
            for variant in item["variants"]["nodes"]
        ]
        if not variant_ids:
            raise RuntimeError(f"No variants found for expected supplier {vendor!r}")
        if len(variant_ids) > 250:
            raise RuntimeError(f"{vendor!r} exceeds Shopify's 250-ID mutation limit")
        plan.append(
            {
                "vendor": vendor,
                "profile_name": spec["profile"],
                "rate_cad": spec["rate"],
                "location": locations_by_name[spec["location"]],
                "products": supplier_items,
                "variant_ids": variant_ids,
            }
        )

    total_variants = sum(len(row["variant_ids"]) for row in plan)
    if total_variants != EXPECTED_VARIANTS:
        raise RuntimeError(
            f"Collective variant count changed: expected {EXPECTED_VARIANTS} from approved audit, found {total_variants}"
        )

    return {
        "captured_at": datetime.now(timezone.utc).isoformat(),
        "scopes": sorted(scopes),
        "profiles": profiles,
        "locations": locations,
        "collective_items": items,
        "plan": plan,
    }


def profile_input(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "name": row["profile_name"],
        "variantsToAssociate": row["variant_ids"],
        "locationGroupsToCreate": [
            {
                "locationsToAdd": [row["location"]["id"]],
                "zonesToCreate": [
                    {
                        "name": "Canada",
                        "countries": [
                            {"code": "CA", "includeAllProvinces": True}
                        ],
                        "methodDefinitionsToCreate": [
                            {
                                "name": "Standard",
                                "description": "Standard shipping within Canada",
                                "active": True,
                                "rateDefinition": {
                                    "price": {
                                        "amount": row["rate_cad"],
                                        "currencyCode": "CAD",
                                    }
                                },
                            }
                        ],
                    }
                ],
            }
        ],
    }


def compact_plan(state: dict[str, Any]) -> list[dict[str, Any]]:
    return [
        {
            "vendor": row["vendor"],
            "profile_name": row["profile_name"],
            "rate_cad": row["rate_cad"],
            "location_id": row["location"]["id"],
            "location_name": row["location"]["name"],
            "products": len(row["products"]),
            "variants": len(row["variant_ids"]),
        }
        for row in state["plan"]
    ]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true")
    args = parser.parse_args()

    config = load_config()
    with ShopifyClient(config, TokenManager(config)) as client:
        state = build_state(client)
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        snapshot_path = OUTPUT_DIR / "backups" / f"collective_shipping_{stamp}.json"
        snapshot_path.parent.mkdir(parents=True, exist_ok=True)
        snapshot_path.write_text(
            json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8"
        )

        print(json.dumps({"mode": "commit" if args.commit else "dry-run", "plan": compact_plan(state)}, indent=2, ensure_ascii=False))
        print(f"Snapshot: {snapshot_path}")
        if not args.commit:
            return

        # Start with the smallest paid supplier as a canary, then proceed in
        # ascending variant count. Each create mutation is atomic in Shopify.
        created = []
        for row in sorted(state["plan"], key=lambda item: len(item["variant_ids"])):
            payload = client.execute(
                CREATE_PROFILE_MUTATION, {"profile": profile_input(row)}
            )["deliveryProfileCreate"]
            if payload["userErrors"]:
                raise RuntimeError(
                    f"Failed creating {row['profile_name']}: {payload['userErrors']}; "
                    f"successfully created before failure: {[x['name'] for x in created]}"
                )
            profile = payload["profile"]
            if not profile:
                raise RuntimeError(f"Shopify returned no profile for {row['profile_name']}")
            created.append(profile)
            print(
                f"CREATED {profile['name']}: {profile['productVariantsCount']['count']} variants, "
                f"CAD ${row['rate_cad']}"
            )

        post_profiles = client.execute(PROFILES_QUERY)["deliveryProfiles"]["nodes"]
        post_by_name = {profile["name"]: profile for profile in post_profiles}
        verification = []
        for expected in compact_plan(state):
            profile = post_by_name.get(expected["profile_name"])
            if not profile:
                raise RuntimeError(f"Post-write verification missing {expected['profile_name']}")
            count = profile["productVariantsCount"]["count"]
            if count != expected["variants"]:
                raise RuntimeError(
                    f"Variant-count mismatch for {expected['profile_name']}: "
                    f"expected {expected['variants']}, got {count}"
                )
            verification.append(
                {
                    "name": profile["name"],
                    "id": profile["id"],
                    "variants": count,
                    "origin_locations": profile["originLocationCount"],
                    "locations_without_rates": profile["locationsWithoutRatesCount"],
                    "location_groups": profile["profileLocationGroups"],
                }
            )

        final = {
            "completed_at": datetime.now(timezone.utc).isoformat(),
            "snapshot": str(snapshot_path),
            "general_profile_unchanged": next(
                profile for profile in post_profiles if profile["id"] == GENERAL_PROFILE_ID
            )
            == next(profile for profile in state["profiles"] if profile["id"] == GENERAL_PROFILE_ID),
            "collective_remaining_variants": next(
                profile["productVariantsCount"]["count"]
                for profile in post_profiles
                if profile["id"] == COLLECTIVE_PROFILE_ID
            ),
            "profiles": verification,
        }
        verification_path = OUTPUT_DIR / f"collective_shipping_verification_{stamp}.json"
        verification_path.write_text(
            json.dumps(final, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        print(json.dumps(final, indent=2, ensure_ascii=False))
        print(f"Verification: {verification_path}")


if __name__ == "__main__":
    main()
