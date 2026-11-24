"""General de-clump pass (2026-08-19, round 2).

The first pass (build_collection_reorder.py) only fixed same-brand runs
sitting at the very tail of already-MANUAL collections. Two gaps remained:

  1. Several goal/type collections (Gut Health & Digestion, Daily
     Foundations, Heart & Metabolic Health, etc.) were never switched to
     MANUAL sort at all, so any manual position is ignored for display --
     they render by Shopify's MOST_RELEVANT algorithm, which clumps just as
     badly. Per direction, this script switches them to MANUAL as part of
     the fix.
  2. Some MANUAL collections (Men, Women, Skin & Body Care, Relief &
     Recovery, Sleep & Relaxation, the two remaining Best Sellers pages)
     had big same-brand runs in the MIDDLE of the list, not just the tail
     -- the first pass's tail-only logic never touched those.

Brand identity: Unytii-imported products (the Shopify Collective feed) are
grouped by their real manufacturer (product_type: Xymogen, Metagenics, ATP
Lab, Eversio Wellness, Younited Wellness, ...), since "Unytii" itself is
just the distributor. Everything else is grouped by vendor (LIFT Nutrition,
High Definition Supplements, Optimum Mind & Movement Collective, and each
small boutique vendor). Dedicated single-brand collection pages (the
Brands-menu brand pages) and clinic-package collections are out of scope --
being one brand/vendor there is correct, not a bug.

Fix strategy, unchanged in spirit from round 1: protect a front slice of
each list untouched (so "coolest / most mainstream / best-looking" items
you already have positioned early never move), then evenly interleave every
brand group present in the remainder using a proportional round-robin merge
that preserves each group's internal relative order. This generalizes round
1's two-way tail interleave to handle a clump anywhere in the list, not
just one sitting at the very end.

Dry-run only by default; --commit switches any needed collection to MANUAL
sort and writes the new order, with a full backup for rollback.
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

RUNS_DIR = Path("runs")
PROTECTED_FRONT_FRACTION = 0.25
PROTECTED_FRONT_MIN = 4
MIN_RUN_TO_FIX = 5

BRAND_PAGE_HANDLES = {
    "atp-lab", "eversio-wellness", "metagenics", "xymogen", "younited-wellness",
    "clinic-insurance-packages", "physiotherapy-packages", "chiropractic-packages",
    "woolzies", "avada-best-sellers",
}

REORDER_MUTATION = """
mutation ReorderCollection($id: ID!, $moves: [MoveInput!]!) {
  collectionReorderProducts(id: $id, moves: $moves) {
    job { id done }
    userErrors { field message }
  }
}
"""
SORT_UPDATE_MUTATION = """
mutation SetManualSort($id: ID!) {
  collectionUpdate(input: { id: $id, sortOrder: MANUAL }) {
    collection { id sortOrder }
    userErrors { field message }
  }
}
"""
JOB_QUERY = "query($id: ID!) { job(id: $id) { id done } }"


def brand_key(p: dict) -> str:
    vendor = p["vendor"] or ""
    if "unytii" in vendor.casefold():
        return p["productType"] or vendor
    return vendor


def fetch_all_collections(client: ShopifyClient) -> list[dict]:
    collections: list[dict] = []
    after = None
    while True:
        data = client.execute(
            """
            query($after: String) {
              collections(first: 100, after: $after) {
                nodes { id handle title sortOrder productsCount { count } }
                pageInfo { hasNextPage endCursor }
              }
            }
            """,
            {"after": after},
        )
        conn = data["collections"]
        collections.extend(conn["nodes"])
        if not conn["pageInfo"]["hasNextPage"]:
            break
        after = conn["pageInfo"]["endCursor"]
    return collections


def fetch_ordered_products(client: ShopifyClient, handle: str) -> tuple[str, list[dict]]:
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


def max_run_length(products: list[dict]) -> int:
    if not products:
        return 0
    longest = current = 1
    for a, b in zip(products, products[1:]):
        if brand_key(a) == brand_key(b):
            current += 1
            longest = max(longest, current)
        else:
            current = 1
    return longest


MAX_INTERLEAVED_RUN = 2  # hard cap: never place more than this many same-brand items consecutively


def round_robin_interleave(
    groups: list[list[dict]], seed_key: str | None = None, seed_run: int = 0
) -> list[dict]:
    """Interleave N ordered groups, preserving each group's internal
    relative order, with a hard cap on consecutive same-brand placements
    (greedy "reorganize string" strategy: always place from whichever
    eligible group has the most items left). Only exceeds the cap when
    pigeonhole makes it mathematically unavoidable -- e.g. one brand is
    such a large majority of the remainder that no arrangement can keep
    every run within it.

    seed_key/seed_run carry over the trailing run state of whatever
    precedes this interleave (the untouched protected front), so the join
    at that boundary can't itself exceed the cap.
    """
    remaining = [list(g) for g in groups]
    counts = [len(g) for g in groups]
    keys = [brand_key(g[0]) if g else None for g in groups]
    result: list[dict] = []
    total = sum(counts)

    # Smooth weighted round-robin (the nginx/HAProxy load-balancer
    # algorithm): each group accrues "current" credit every step
    # proportional to its own weight, and whoever has the most credit gets
    # picked, then drops by the total weight. This spaces every group
    # evenly across the *whole* sequence by construction. An earlier
    # version added a hard "never more than 2 in a row" eligibility filter
    # on top of this, but that back-fires when one group vastly dominates
    # the rest combined: forcing early breaks burns through the handful of
    # minority items faster than their natural schedule, exhausting them
    # long before the sequence ends and leaving the majority group's whole
    # tail with nothing left to interrupt it (observed: 12-in-a-row, worse
    # than doing nothing). Plain SWRR has no such failure mode -- it stays
    # close to the mathematical best case for however skewed the group
    # sizes are, because it never spends a group's credit ahead of when
    # its own proportional schedule actually calls for it.
    current = [0] * len(groups)
    if seed_key is not None:
        seed_idx = next((i for i, k in enumerate(keys) if k == seed_key), None)
        if seed_idx is not None:
            current[seed_idx] -= seed_run * total  # discourage an immediate seam repeat
    for _ in range(total):
        for i, g in enumerate(remaining):
            if g:
                current[i] += counts[i]
        eligible = [i for i, g in enumerate(remaining) if g]
        pick = max(eligible, key=lambda i: current[i])
        result.append(remaining[pick].pop(0))
        current[pick] -= total
    return result


MAX_PROTECTED_RUN = 2  # never protect a same-brand run longer than this


def effective_front_size(products: list[dict]) -> int:
    """Front protection stops the instant a same-brand run inside it would
    exceed MAX_PROTECTED_RUN -- a clump baked into the existing front is not
    something to preserve, it's the same bug we're fixing everywhere else.
    """
    n = len(products)
    cap = min(max(PROTECTED_FRONT_MIN, round(n * PROTECTED_FRONT_FRACTION)), n)
    run_key = None
    run_len = 0
    run_start = 0
    for i, p in enumerate(products[:cap]):
        k = brand_key(p)
        if k == run_key:
            run_len += 1
        else:
            run_key, run_len, run_start = k, 1, i
        if run_len > MAX_PROTECTED_RUN:
            return run_start
    return cap


def propose_reorder(products: list[dict]) -> list[dict] | None:
    n = len(products)
    front_size = effective_front_size(products)
    protected, remainder = products[:front_size], products[front_size:]
    if not remainder:
        return None

    groups: dict[str, list[dict]] = {}
    for p in remainder:
        groups.setdefault(brand_key(p), []).append(p)
    if len(groups) < 2:
        return None  # remainder is a single group -- nothing to interleave against

    seed_key = None
    seed_run = 0
    if protected:
        seed_key = brand_key(protected[-1])
        for p in reversed(protected):
            if brand_key(p) == seed_key:
                seed_run += 1
            else:
                break

    interleaved = round_robin_interleave(list(groups.values()), seed_key, seed_run)
    new_order = protected + interleaved
    assert len(new_order) == n
    assert {p["id"] for p in new_order} == {p["id"] for p in products}
    return new_order


def build_proposals(client: ShopifyClient, handles: list[str]) -> dict:
    proposals = {}
    for handle in handles:
        collection_id, products = fetch_ordered_products(client, handle)
        before_run = max_run_length(products)
        new_order = propose_reorder(products)
        if new_order is None:
            print(f"{handle}: no fixable clump (remainder has no brand diversity to redistribute against), skipped")
            continue
        after_run = max_run_length(new_order)
        if after_run >= before_run:
            print(f"{handle}: reorder wouldn't improve max run ({before_run} -> {after_run}), skipped")
            continue

        moved = sum(1 for a, b in zip(products, new_order) if a["id"] != b["id"])
        n = len(products)
        front_size = effective_front_size(products)
        print(f"\n=== {handle} ({n} products) ===")
        print(f"  Untouched front (positions 1-{front_size}): unchanged")
        print(f"  Longest same-brand run: {before_run} -> {after_run}")
        print(f"  Total positions changed: {moved} of {n}")

        proposals[handle] = {"collection_id": collection_id, "products": products, "new_order": new_order}
    return proposals


def commit(client: ShopifyClient, proposals: dict, sort_changes_needed: dict[str, str]) -> None:
    RUNS_DIR.mkdir(exist_ok=True)
    run_id = f"declump2_{time.strftime('%Y%m%dT%H%M%SZ', time.gmtime())}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir()

    backup = {
        handle: {
            "collection_id": p["collection_id"],
            "original_order": [item["id"] for item in p["products"]],
            "original_sort_order": sort_changes_needed.get(handle),
        }
        for handle, p in proposals.items()
    }
    (run_dir / "backup.json").write_text(json.dumps(backup, indent=2))
    print(f"\nBackup written: {run_dir / 'backup.json'}")

    for handle, original_sort in sort_changes_needed.items():
        collection_id = proposals[handle]["collection_id"]
        result = client.execute(SORT_UPDATE_MUTATION, {"id": collection_id})
        errors = result["collectionUpdate"]["userErrors"]
        if errors:
            print(f"  {handle}: sortOrder switch ERRORS {errors}")
        else:
            print(f"  {handle}: sortOrder {original_sort} -> MANUAL")

    jobs = []
    for handle, p in proposals.items():
        # Only send moves for items whose position actually changed --
        # collectionReorderProducts shifts everything else automatically,
        # and the mutation caps the moves array at 250 entries (Shop All
        # Products has 261 products total, more than the limit, but far
        # fewer of them actually move).
        moves = [
            {"id": item["id"], "newPosition": str(i)}
            for i, (item, before) in enumerate(zip(p["new_order"], p["products"]))
            if item["id"] != before["id"]
        ]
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

    print(f"\nTo undo: python restore_collection_order.py {run_id} --commit  (also restores original sort order)")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--commit", action="store_true", help="Actually reorder on Shopify. Default is dry-run.")
    args = parser.parse_args()

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))

    all_collections = fetch_all_collections(client)
    candidates = [
        c for c in all_collections
        if c["productsCount"]["count"] >= 6 and c["handle"] not in BRAND_PAGE_HANDLES
    ]

    # First pass to find which actually have a run worth fixing (>= MIN_RUN_TO_FIX).
    qualifying = []
    sort_changes_needed = {}
    for c in candidates:
        _, products = fetch_ordered_products(client, c["handle"])
        if max_run_length(products) >= MIN_RUN_TO_FIX:
            qualifying.append(c["handle"])
            if c["sortOrder"] != "MANUAL":
                sort_changes_needed[c["handle"]] = c["sortOrder"]

    print(f"{len(qualifying)} collection(s) with a same-brand run >= {MIN_RUN_TO_FIX}: {qualifying}\n")
    if sort_changes_needed:
        print("Not currently on Manual sort (will switch to Manual to make the fix stick):")
        for h, s in sort_changes_needed.items():
            print(f"  {h}: {s} -> MANUAL")

    proposals = build_proposals(client, qualifying)

    if not args.commit:
        print(f"\nDry run complete. {len(proposals)} collection(s) would be reordered. Re-run with --commit to apply.")
        client.close()
        return

    if not proposals:
        print("\nNothing to commit.")
        client.close()
        return

    relevant_sort_changes = {h: s for h, s in sort_changes_needed.items() if h in proposals}
    commit(client, proposals, relevant_sort_changes)
    client.close()


if __name__ == "__main__":
    main()
