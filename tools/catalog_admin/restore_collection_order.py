"""Restore collection product order from a backup written by
build_collection_reorder.py --commit (runs/reorder_<timestamp>/backup.json).

Dry-run by default; pass --commit to actually write the restore.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

REORDER_MUTATION = """
mutation ReorderCollection($id: ID!, $moves: [MoveInput!]!) {
  collectionReorderProducts(id: $id, moves: $moves) {
    job { id done }
    userErrors { field message }
  }
}
"""

SORT_RESTORE_MUTATION = """
mutation RestoreSort($id: ID!, $sortOrder: CollectionSortOrder!) {
  collectionUpdate(input: { id: $id, sortOrder: $sortOrder }) {
    collection { id sortOrder }
    userErrors { field message }
  }
}
"""

JOB_QUERY = "query($id: ID!) { job(id: $id) { id done } }"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("run_id", help="e.g. reorder_20260819T150000Z")
    parser.add_argument("--commit", action="store_true", help="Actually write the restore. Default is dry-run.")
    args = parser.parse_args()

    backup_path = Path("runs") / args.run_id / "backup.json"
    if not backup_path.exists():
        print(f"No backup found at {backup_path}")
        sys.exit(1)
    backup = json.loads(backup_path.read_text())

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))

    print(f"Restoring {len(backup)} collection(s) from {backup_path}")
    if not args.commit:
        for handle, entry in backup.items():
            print(f"  would restore: {handle} ({len(entry['original_order'])} products)")
        print("\nDry run complete. Re-run with --commit to apply.")
        client.close()
        return

    for handle, entry in backup.items():
        original_sort = entry.get("original_sort_order")
        if not original_sort:
            continue
        result = client.execute(SORT_RESTORE_MUTATION, {"id": entry["collection_id"], "sortOrder": original_sort})
        errors = result["collectionUpdate"]["userErrors"]
        if errors:
            print(f"  {handle}: sortOrder restore ERRORS {errors}")
        else:
            print(f"  {handle}: sortOrder restored to {original_sort}")

    jobs = []
    for handle, entry in backup.items():
        moves = [{"id": pid, "newPosition": str(i)} for i, pid in enumerate(entry["original_order"])]
        result = client.execute(REORDER_MUTATION, {"id": entry["collection_id"], "moves": moves})
        payload = result["collectionReorderProducts"]
        if payload["userErrors"]:
            print(f"  {handle}: ERRORS {payload['userErrors']}")
            continue
        job = payload["job"]
        print(f"  {handle}: restore queued (job {job['id']})")
        jobs.append((handle, job["id"]))

    print("\nWaiting for restore jobs to complete...")
    pending = {jid: handle for handle, jid in jobs}
    for _ in range(30):
        if not pending:
            break
        time.sleep(1)
        for jid in list(pending):
            data = client.execute(JOB_QUERY, {"id": jid})
            if data["job"]["done"]:
                print(f"  done: {pending.pop(jid)}")
    if pending:
        print(f"  still pending after wait (will finish async): {list(pending.values())}")

    client.close()


if __name__ == "__main__":
    main()
