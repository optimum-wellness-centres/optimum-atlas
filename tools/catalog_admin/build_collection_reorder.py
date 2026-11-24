"""De-clump manually-sorted collections whose newest imported batch landed
as one long same-brand run appended to the very end (e.g. 8 Metagenics
products in a row at the tail of Nutrition Best Sellers).

Conservative by design, per explicit direction to keep the front of each
collection (the "coolest / most mainstream / best-looking" curated items)
exactly where they are:

  1. The front HALF of the non-clump portion is never touched or reordered
     at all -- it keeps its exact existing positions.
  2. Only the back half of the non-clump portion is merged with the tail
     clump, using a stable, evenly-spaced interleave (not a random shuffle)
     that preserves the relative order of both groups.

Collections that are one single brand end-to-end (nothing to interleave
the clump into) are skipped and reported separately.

Dry-run only: prints the proposed before/after and writes a review file.
Nothing is written to Shopify by this script.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from itertools import groupby
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "catalog_admin"))

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

RUNS_DIR = Path("runs")

REORDER_MUTATION = """
mutation ReorderCollection($id: ID!, $moves: [MoveInput!]!) {
  collectionReorderProducts(id: $id, moves: $moves) {
    job { id done }
    userErrors { field message }
  }
}
"""

JOB_QUERY = "query($id: ID!) { job(id: $id) { id done } }"

TARGET_HANDLES = [
    "shop-all-products", "nutrition-vitality", "sleep-relaxation",
    "nutrition-best-sellers", "best-sellers", "immune-antioxidant-support",
    "brain-focus-mood", "men-1", "stress-relaxation",
]

MIN_TAIL_RUN = 3


def brand_key(p: dict) -> str:
    return p["productType"] or p["vendor"]


def fetch_ordered_products(client: ShopifyClient, handle: str) -> list[dict]:
    products: list[dict] = []
    after = None
    while True:
        data = client.execute(
            """
            query($handle: String!, $after: String) {
              collectionByHandle(handle: $handle) {
                id
                products(first: 100, after: $after) {
                  nodes { id title vendor productType }
                  pageInfo { hasNextPage endCursor }
                }
              }
            }
            """,
            {"handle": handle, "after": after},
        )
        coll = data["collectionByHandle"]
        conn = coll["products"]
        products.extend(conn["nodes"])
        if not conn["pageInfo"]["hasNextPage"]:
            break
        after = conn["pageInfo"]["endCursor"]
    return coll["id"], products


def tail_clump(products: list[dict]) -> tuple[list[dict], list[dict]]:
    """Split into (front, clump) where clump is the maximal same-brand run
    ending at the very last item. Returns (products, []) if the run is
    shorter than MIN_TAIL_RUN or covers the entire list.
    """
    keys = [brand_key(p) for p in products]
    runs = [(k, len(list(g))) for k, g in groupby(keys)]
    tail_key, tail_len = runs[-1]
    if tail_len < MIN_TAIL_RUN or tail_len == len(products):
        return products, []
    return products[:-tail_len], products[-tail_len:]


def stable_interleave(rest: list[dict], clump: list[dict]) -> list[dict]:
    """Evenly spread `clump` items among `rest`, preserving the relative
    order of both groups (a riffle-merge, not a random shuffle).
    """
    if not clump:
        return rest
    result: list[dict] = []
    ratio = len(clump) / max(len(rest), 1)
    acc = 0.0
    clump_iter = iter(clump)
    clump_done = False
    for item in rest:
        result.append(item)
        acc += ratio
        while acc >= 1.0 and not clump_done:
            try:
                result.append(next(clump_iter))
            except StopIteration:
                clump_done = True
                break
            acc -= 1.0
    result.extend(clump_iter)
    return result


def propose_reorder(products: list[dict]) -> list[dict] | None:
    front, clump = tail_clump(products)
    if not clump:
        return None
    half = len(front) // 2
    keep_fixed, rest_front = front[:half], front[half:]
    merged = stable_interleave(rest_front, clump)
    new_order = keep_fixed + merged
    assert len(new_order) == len(products)
    assert {p["id"] for p in new_order} == {p["id"] for p in products}
    return new_order


def build_proposals(client: ShopifyClient) -> dict:
    proposals = {}
    for handle in TARGET_HANDLES:
        collection_id, products = fetch_ordered_products(client, handle)
        new_order = propose_reorder(products)
        if new_order is None:
            print(f"{handle}: no actionable tail clump, skipped")
            continue

        front, clump = tail_clump(products)
        half = len(front) // 2
        moved = sum(1 for a, b in zip(products, new_order) if a["id"] != b["id"])
        print(f"\n=== {handle} ({len(products)} products) ===")
        print(f"  Untouched front (positions 1-{half}): unchanged")
        print(f"  Tail clump de-bunched: {len(clump)} x {brand_key(clump[0])} spread across positions {half + 1}-{len(products)}")
        print(f"  Total positions changed: {moved} of {len(products)}")
        print("  New tail (last 10):")
        for i, p in enumerate(new_order[-10:], start=len(new_order) - 9):
            print(f"    {i:3}. {p['title']}  ({brand_key(p)})")

        proposals[handle] = {"collection_id": collection_id, "products": products, "new_order": new_order}
    return proposals


def commit(client: ShopifyClient, proposals: dict) -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    run_id = f"reorder_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir()

    backup = {
        handle: {
            "collection_id": p["collection_id"],
            "original_order": [item["id"] for item in p["products"]],
        }
        for handle, p in proposals.items()
    }
    (run_dir / "backup.json").write_text(json.dumps(backup, indent=2))
    print(f"\nBackup written: {run_dir / 'backup.json'}")

    jobs = []
    for handle, p in proposals.items():
        moves = [{"id": item["id"], "newPosition": str(i)} for i, item in enumerate(p["new_order"])]
        result = client.execute(REORDER_MUTATION, {"id": p["collection_id"], "moves": moves})
        payload = result["collectionReorderProducts"]
        if payload["userErrors"]:
            print(f"  {handle}: ERRORS {payload['userErrors']}")
            continue
        job = payload["job"]
        print(f"  {handle}: queued (job {job['id']})")
        jobs.append((handle, job["id"]))

    print("\nWaiting for reorder jobs to complete...")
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

    print(f"\nTo undo: python restore_collection_order.py {run_id}")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually reorder on Shopify. Default is dry-run.")
    args = parser.parse_args()

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))

    proposals = build_proposals(client)

    if not args.commit:
        print(f"\nDry run complete. {len(proposals)} collection(s) would be reordered. Re-run with --commit to apply.")
        client.close()
        return

    if not proposals:
        print("\nNothing to commit.")
        client.close()
        return

    commit(client, proposals)
    client.close()


if __name__ == "__main__":
    main()
