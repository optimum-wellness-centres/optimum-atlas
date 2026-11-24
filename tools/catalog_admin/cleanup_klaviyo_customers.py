"""Preview and safely delete a specified Klaviyo customer import.

Preview is the default and only reads Shopify. It enumerates the complete
customer set, applies the timestamp/order predicates locally, and writes a
private immutable JSON/CSV snapshot under the gitignored output directory.

Deletion requires both the exact snapshot path and its generated confirmation
phrase. Before deleting anything, every snapshotted customer is re-read and
the script aborts if any customer has gained an order or otherwise differs
from the snapshot.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient
from catalog_admin.local_settings import setting


IMPORT_STARTED_AT = setting("klaviyo_import_started_at")
OUTPUT_DIR = Path(__file__).parent / "output" / "customer_cleanup"

CUSTOMERS_QUERY = """
query KlaviyoCustomerPreview($after: String) {
  customers(first: 250, after: $after, sortKey: CREATED_AT) {
    edges {
      node {
        id
        createdAt
        updatedAt
        numberOfOrders
        defaultEmailAddress { emailAddress }
      }
    }
    pageInfo { hasNextPage endCursor }
  }
}
"""

NODES_QUERY = """
query KlaviyoCustomerPreflight($ids: [ID!]!) {
  nodes(ids: $ids) {
    ... on Customer {
      id
      createdAt
      numberOfOrders
      defaultEmailAddress { emailAddress }
    }
  }
}
"""

DELETE_MUTATION = """
mutation KlaviyoCustomerDelete($id: ID!) {
  customerDelete(input: {id: $id}) {
    deletedCustomerId
    userErrors { field message }
  }
}
"""


def parse_timestamp(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def confirmation_phrase(customers: list[dict[str, Any]]) -> str:
    digest_input = "\n".join(sorted(customer["id"] for customer in customers))
    digest = hashlib.sha256(digest_input.encode("utf-8")).hexdigest()[:12].upper()
    return f"DELETE {len(customers)} CUSTOMERS {digest}"


def fetch_all_customers(client: ShopifyClient) -> list[dict[str, Any]]:
    return list(
        client.paginate(
            CUSTOMERS_QUERY,
            {"after": None},
            ("customers",),
        )
    )


def write_private(path: Path, content: str) -> None:
    path.write_text(content, encoding="utf-8")
    os.chmod(path, 0o600)


def preview(client: ShopifyClient) -> None:
    cutoff = parse_timestamp(IMPORT_STARTED_AT)
    all_customers = fetch_all_customers(client)
    candidates = []
    nonzero_in_window = []

    for customer in all_customers:
        if parse_timestamp(customer["createdAt"]) < cutoff:
            continue
        order_count = int(customer["numberOfOrders"])
        if order_count != 0:
            nonzero_in_window.append(customer)
            continue
        email_node = customer.get("defaultEmailAddress") or {}
        candidates.append(
            {
                "id": customer["id"],
                "created_at": customer["createdAt"],
                "updated_at": customer["updatedAt"],
                "orders_count": order_count,
                "email": email_node.get("emailAddress") or "",
            }
        )

    if nonzero_in_window:
        raise RuntimeError(
            f"Safety stop: {len(nonzero_in_window)} customer(s) in the import "
            "window have orders. No snapshot was written."
        )
    if not candidates:
        raise RuntimeError("No zero-order customers found in the import window.")
    missing_email = [customer for customer in candidates if not customer["email"]]
    if missing_email:
        raise RuntimeError(
            f"Safety stop: {len(missing_email)} candidate(s) have no readable email."
        )

    candidates.sort(key=lambda customer: (customer["created_at"], customer["id"]))
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    phrase = confirmation_phrase(candidates)
    snapshot = {
        "schema_version": 1,
        "generated_at": generated_at,
        "selection": {
            "created_at_gte": IMPORT_STARTED_AT,
            "orders_count_eq": 0,
            "applied_locally_after_enumerating_all_customers": True,
        },
        "observed_customer_count": len(all_customers),
        "candidate_count": len(candidates),
        "earliest_created_at": candidates[0]["created_at"],
        "latest_created_at": candidates[-1]["created_at"],
        "confirmation_phrase": phrase,
        "customers": candidates,
    }

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    json_path = OUTPUT_DIR / f"klaviyo_customer_snapshot_{stamp}.json"
    csv_path = OUTPUT_DIR / f"klaviyo_customer_preview_{stamp}.csv"
    write_private(json_path, json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n")
    with csv_path.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=("email", "created_at", "orders_count", "customer_id"),
        )
        writer.writeheader()
        for customer in candidates:
            writer.writerow(
                {
                    "email": customer["email"],
                    "created_at": customer["created_at"],
                    "orders_count": customer["orders_count"],
                    "customer_id": customer["id"],
                }
            )
    os.chmod(csv_path, 0o600)

    print(f"All customers observed: {len(all_customers)}")
    print(f"Zero-order deletion candidates: {len(candidates)}")
    print(f"Earliest createdAt: {candidates[0]['created_at']}")
    print(f"Latest createdAt: {candidates[-1]['created_at']}")
    print(f"Full email preview: {csv_path}")
    print(f"Immutable ID snapshot: {json_path}")
    print(f"Required confirmation: {phrase}")
    print("No customers were deleted.")


def chunked(values: list[str], size: int) -> list[list[str]]:
    return [values[index:index + size] for index in range(0, len(values), size)]


def preflight(client: ShopifyClient, snapshot: dict[str, Any]) -> None:
    expected = {customer["id"]: customer for customer in snapshot["customers"]}
    current: dict[str, dict[str, Any]] = {}
    for ids in chunked(list(expected), 100):
        for node in client.execute(NODES_QUERY, {"ids": ids})["nodes"]:
            if node is not None:
                current[node["id"]] = node

    errors = []
    for customer_id, old in expected.items():
        now = current.get(customer_id)
        if now is None:
            errors.append(f"{customer_id}: missing before deletion")
            continue
        email_node = now.get("defaultEmailAddress") or {}
        current_email = email_node.get("emailAddress") or ""
        if now["createdAt"] != old["created_at"]:
            errors.append(f"{customer_id}: createdAt changed")
        if int(now["numberOfOrders"]) != 0:
            errors.append(f"{customer_id}: now has {now['numberOfOrders']} order(s)")
        if current_email.casefold() != old["email"].casefold():
            errors.append(f"{customer_id}: email changed")
    if errors:
        detail = "\n".join(errors[:25])
        raise RuntimeError(
            f"Preflight failed for {len(errors)} customer(s); nothing was deleted.\n{detail}"
        )


def delete_snapshot(
    client: ShopifyClient,
    snapshot_path: Path,
    supplied_confirmation: str,
) -> None:
    snapshot = json.loads(snapshot_path.read_text(encoding="utf-8"))
    customers = snapshot.get("customers") or []
    expected_phrase = confirmation_phrase(customers)
    if snapshot.get("confirmation_phrase") != expected_phrase:
        raise RuntimeError("Snapshot confirmation hash is invalid; refusing deletion.")
    if supplied_confirmation != expected_phrase:
        raise RuntimeError(
            f"Confirmation mismatch. Required exact phrase: {expected_phrase}"
        )

    preflight(client, snapshot)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    result_path = OUTPUT_DIR / f"klaviyo_customer_deletion_{stamp}.json"
    results = {
        "started_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "snapshot": str(snapshot_path),
        "expected_count": len(customers),
        "deleted": [],
        "failed": [],
    }

    for index, customer in enumerate(customers, start=1):
        payload = client.execute(DELETE_MUTATION, {"id": customer["id"]})[
            "customerDelete"
        ]
        if payload["userErrors"] or payload["deletedCustomerId"] != customer["id"]:
            results["failed"].append(
                {
                    "id": customer["id"],
                    "errors": payload["userErrors"],
                    "returned_id": payload["deletedCustomerId"],
                }
            )
        else:
            results["deleted"].append(customer["id"])
        if index % 25 == 0:
            write_private(result_path, json.dumps(results, indent=2) + "\n")

    results["completed_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    write_private(result_path, json.dumps(results, indent=2) + "\n")
    print(f"Deleted: {len(results['deleted'])}")
    print(f"Failed: {len(results['failed'])}")
    print(f"Deletion results: {result_path}")
    if results["failed"]:
        raise RuntimeError("One or more customer deletions failed; inspect the result file.")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--delete-snapshot", type=Path)
    parser.add_argument("--confirm")
    args = parser.parse_args()
    if bool(args.delete_snapshot) != bool(args.confirm):
        parser.error("--delete-snapshot and --confirm must be provided together")

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    try:
        if args.delete_snapshot:
            delete_snapshot(client, args.delete_snapshot, args.confirm)
        else:
            preview(client)
    finally:
        client.close()


if __name__ == "__main__":
    main()
