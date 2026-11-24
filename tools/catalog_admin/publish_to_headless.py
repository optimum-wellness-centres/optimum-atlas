"""Publish ACTIVE products that are missing from the Headless sales channel.

Dry-run by default: lists every ACTIVE product not published to the Headless
publication and writes the list to output/headless_missing_<stamp>.csv.

    python publish_to_headless.py                         # dry run
    python publish_to_headless.py --commit [--only ids.txt]  # publish (all, or listed gids)
    python publish_to_headless.py --rollback <backup.json>   # unpublish exactly what we published
    python publish_to_headless.py --verify-storefront <backup.json>  # needs HEADLESS_STOREFRONT_TOKEN

Only ``publishablePublish`` / ``publishableUnpublish`` against the single
Headless publication are ever called. Other channel publications, inventory,
prices and variants are never read for writing or touched. Before committing,
each product's full channel list is recorded in a JSON backup and re-checked
afterwards to prove no other channel changed.
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient
from catalog_admin.local_settings import setting, shopify_id

HEADLESS_PUBLICATION_ID = shopify_id("Publication", "publish_to_headless_publication_01")
HEADLESS_NAME = setting("headless_name")
OUTPUT = Path(__file__).parent / "output"
BACKUP_DIR = OUTPUT / "backups"

PRODUCTS_QUERY = """
query HeadlessAudit($after: String, $pub: ID!) {
  products(first: 100, after: $after, query: "status:active") {
    pageInfo { hasNextPage endCursor }
    nodes {
      id title handle vendor status
      onHeadless: publishedOnPublication(publicationId: $pub)
      resourcePublicationsV2(first: 20, onlyPublished: false) {
        nodes { isPublished publication { id name } }
      }
    }
  }
}
"""

PUBLISH = """
mutation HeadlessPublish($id: ID!, $input: [PublicationInput!]!) {
  publishablePublish(id: $id, input: $input) { userErrors { field message } }
}
"""

UNPUBLISH = """
mutation HeadlessUnpublish($id: ID!, $input: [PublicationInput!]!) {
  publishableUnpublish(id: $id, input: $input) { userErrors { field message } }
}
"""

STATE_QUERY = """
query HeadlessState($id: ID!, $pub: ID!) {
  product(id: $id) {
    id title handle
    onHeadless: publishedOnPublication(publicationId: $pub)
    resourcePublicationsV2(first: 20, onlyPublished: false) {
      nodes { isPublished publication { id name } }
    }
  }
}
"""


def _channels(product: dict) -> list[str]:
    return sorted(
        n["publication"]["name"]
        for n in product["resourcePublicationsV2"]["nodes"]
        if n["isPublished"]
    )


def fetch_active(client: ShopifyClient) -> list[dict]:
    out, after = [], None
    while True:
        page = client.execute(PRODUCTS_QUERY, {"after": after, "pub": HEADLESS_PUBLICATION_ID})["products"]
        out.extend(page["nodes"])
        if not page["pageInfo"]["hasNextPage"]:
            return out
        after = page["pageInfo"]["endCursor"]


def check_publication(client: ShopifyClient) -> None:
    pub = client.execute("query($id: ID!){ publication(id: $id){ id name } }", {"id": HEADLESS_PUBLICATION_ID})
    if not pub["publication"] or pub["publication"]["name"] != HEADLESS_NAME:
        raise SystemExit(f"Headless publication mismatch: {pub}")


def dry_run(client: ShopifyClient, stamp: str) -> list[dict]:
    products = fetch_active(client)
    missing = [p for p in products if not p["onHeadless"]]
    path = OUTPUT / f"headless_missing_{stamp}.csv"
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "title", "handle", "vendor", "current_channels"])
        for p in missing:
            w.writerow([p["id"], p["title"], p["handle"], p["vendor"], " | ".join(_channels(p))])
    print(f"{len(products)} ACTIVE products; {len(products) - len(missing)} already on Headless; "
          f"{len(missing)} missing.")
    print(f"Dry-run list: {path}")
    return missing


def commit(client: ShopifyClient, missing: list[dict], only: set[str] | None, stamp: str) -> None:
    targets = [p for p in missing if only is None or p["id"] in only]
    if only:
        unknown = only - {p["id"] for p in missing}
        if unknown:
            raise SystemExit(f"--only ids not in the missing list (already published or not ACTIVE): {unknown}")
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    backup_path = BACKUP_DIR / f"headless_publish_{stamp}.json"
    backup = {
        "publication_id": HEADLESS_PUBLICATION_ID,
        "created_at": stamp,
        "products": [{"id": p["id"], "handle": p["handle"], "title": p["title"],
                      "channels_before": _channels(p)} for p in targets],
        "results": [],
    }
    backup_path.write_text(json.dumps(backup, indent=2))
    print(f"Backup written: {backup_path}")

    ok, failed = [], []
    for p in targets:
        try:
            errs = client.execute(PUBLISH, {"id": p["id"], "input": [{"publicationId": HEADLESS_PUBLICATION_ID}]})[
                "publishablePublish"]["userErrors"]
        except Exception as exc:  # network/throttle errors: record and continue
            errs = [{"message": str(exc)}]
        if errs:
            failed.append((p, errs))
            continue
        after = client.execute(STATE_QUERY, {"id": p["id"], "pub": HEADLESS_PUBLICATION_ID})["product"]
        expected = sorted(set(_channels(p)) | {HEADLESS_NAME})
        if not after["onHeadless"] or _channels(after) != expected:
            failed.append((p, [{"message": f"post-check mismatch: channels now {_channels(after)}"}]))
        else:
            ok.append(p)

    backup["results"] = (
        [{"id": p["id"], "status": "published"} for p in ok]
        + [{"id": p["id"], "status": "failed", "errors": e} for p, e in failed]
    )
    backup_path.write_text(json.dumps(backup, indent=2))
    print(f"\nPublished: {len(ok)}   Failed: {len(failed)}")
    for p, e in failed:
        print(f"  FAILED {p['title']} ({p['id']}): {e}")
    print(f"To undo: python publish_to_headless.py --rollback {backup_path}")


def rollback(client: ShopifyClient, backup_path: Path) -> None:
    data = json.loads(backup_path.read_text())
    for r in data["results"]:
        if r["status"] != "published":
            continue
        errs = client.execute(UNPUBLISH, {"id": r["id"], "input": [{"publicationId": data["publication_id"]}]})[
            "publishableUnpublish"]["userErrors"]
        print(("FAILED " if errs else "unpublished ") + r["id"] + (f" {errs}" if errs else ""))


def verify_storefront(backup_path: Path, domain: str) -> None:
    token = os.environ.get("HEADLESS_STOREFRONT_TOKEN")
    if not token:
        raise SystemExit("Set HEADLESS_STOREFRONT_TOKEN (Headless channel public token) to verify.")
    data = json.loads(backup_path.read_text())
    published = {r["id"] for r in data["results"] if r["status"] == "published"}
    handles = [p["handle"] for p in data["products"] if p["id"] in published]
    visible, missing = [], []
    for i in range(0, len(handles), 50):
        chunk = handles[i:i + 50]
        q = "{ " + " ".join(
            f'p{j}: product(handle: {json.dumps(h)}) {{ handle availableForSale }}' for j, h in enumerate(chunk)
        ) + " }"
        req = urllib.request.Request(
            f"https://{domain}/api/2026-07/graphql.json",
            data=json.dumps({"query": q}).encode(),
            headers={"Content-Type": "application/json", "X-Shopify-Storefront-Access-Token": token},
        )
        with urllib.request.urlopen(req, timeout=30) as resp:
            body = json.loads(resp.read())
        if body.get("errors"):
            raise SystemExit(f"Storefront API error: {body['errors']}")
        for j, h in enumerate(chunk):
            node = body["data"][f"p{j}"]
            (visible if node else missing).append((h, node and node["availableForSale"]))
    in_stock = sum(1 for _, a in visible if a)
    print(f"Storefront API: {len(visible)}/{len(handles)} published products visible "
          f"({in_stock} availableForSale, {len(visible) - in_stock} visible but out of stock).")
    for h, _ in missing:
        print(f"  NOT VISIBLE: {h}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--only", type=Path, help="file of product gids (one per line) to publish")
    ap.add_argument("--rollback", type=Path)
    ap.add_argument("--verify-storefront", type=Path)
    args = ap.parse_args()

    config = load_config()
    if args.verify_storefront:
        verify_storefront(args.verify_storefront, config.store_domain)
        return
    client = ShopifyClient(config, TokenManager(config))
    try:
        check_publication(client)
        if args.rollback:
            rollback(client, args.rollback)
            return
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        missing = dry_run(client, stamp)
        if args.commit:
            only = None
            if args.only:
                only = {line.strip() for line in args.only.read_text().splitlines() if line.strip()}
            commit(client, missing, only, stamp)
    finally:
        client.close()


if __name__ == "__main__":
    sys.exit(main())
