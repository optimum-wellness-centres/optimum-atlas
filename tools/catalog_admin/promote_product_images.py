"""Swap reviewed replacement images in for the photos Google flagged.

Input: the records written by add_product_images.py (which hold the new media
IDs) plus a targets file mapping each product to the flagged variant.

For each product:
  * the flagged image is the variant's own image, or the featured image when
    the variant has none;
  * if that image was the product's featured image, the new image becomes
    position 0 (primary); otherwise it takes the old image's position, so
    multi-variant products keep their existing main photo;
  * the new image is attached to the flagged variant, and the old image is
    deleted.

Before deleting, every old image file is downloaded into the backup folder
along with the full media order and variant attachments, so --rollback can
re-create it.

    python promote_product_images.py targets.json records... [--commit]
    python promote_product_images.py --rollback output/backups/promote_images_<stamp>/
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

BACKUP_ROOT = Path(__file__).parent / "output" / "backups"

STATE = """
query State($pid: ID!, $vid: ID!) {
  product(id: $pid) {
    id title
    featuredMedia { id }
    media(first: 50) { nodes { id alt ... on MediaImage { image { url width height } } } }
  }
  productVariant(id: $vid) { id title media(first: 1) { nodes { id } } }
}
"""
DELETE = """
mutation Del($pid: ID!, $ids: [ID!]!) {
  productDeleteMedia(productId: $pid, mediaIds: $ids) { deletedMediaIds mediaUserErrors { message } }
}
"""
APPEND = """
mutation Attach($pid: ID!, $vm: [ProductVariantAppendMediaInput!]!) {
  productVariantAppendMedia(productId: $pid, variantMedia: $vm) { userErrors { field message } }
}
"""
DETACH = """
mutation Detach($pid: ID!, $vm: [ProductVariantDetachMediaInput!]!) {
  productVariantDetachMedia(productId: $pid, variantMedia: $vm) { userErrors { field message } }
}
"""
REORDER = """
mutation Reorder($pid: ID!, $moves: [MoveInput!]!) {
  productReorderMedia(id: $pid, moves: $moves) { job { id done } mediaUserErrors { message } }
}
"""
JOB = "query Job($id: ID!) { job(id: $id) { done } }"


def _wait_job(client: ShopifyClient, job: dict | None) -> None:
    if not job:
        return
    for _ in range(40):
        if client.execute(JOB, {"id": job["id"]})["job"]["done"]:
            return
        time.sleep(1.5)


def run(targets_path: Path, record_paths: list[Path], commit: bool) -> None:
    targets = json.loads(targets_path.read_text())  # {product_id: variant_id}
    new_media = {}
    for rp in record_paths:
        for item in json.loads(rp.read_text())["items"]:
            if item.get("status") == "ready":
                new_media[item["product_id"]] = item["media_id"]
    missing = set(targets) - set(new_media)
    if missing:
        raise SystemExit(f"No new image recorded for: {missing}")

    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    bdir = BACKUP_ROOT / f"promote_images_{stamp}"
    log = []
    try:
        for pid, vid in targets.items():
            s = client.execute(STATE, {"pid": pid, "vid": vid})
            prod, var = s["product"], s["productVariant"]
            order = [n["id"] for n in prod["media"]["nodes"]]
            featured = (prod["featuredMedia"] or {}).get("id")
            old = (var["media"]["nodes"][0]["id"] if var["media"]["nodes"] else featured)
            new = new_media[pid]
            if new not in order:
                raise SystemExit(f"{prod['title']}: new media {new} not on product")
            if old == new:
                print(f"skip (already done) {prod['title']}")
                continue
            primary = old == featured
            target_pos = 0 if primary else order.index(old)
            old_node = next(n for n in prod["media"]["nodes"] if n["id"] == old)
            print(f"{'SWAP' if commit else 'would swap'} {prod['title'][:34]:34} | old {old_node['image']['width']}x"
                  f"{old_node['image']['height']} pos {order.index(old)} -> new at pos {target_pos}"
                  f"{' (primary)' if primary else ' (variant)'}")
            entry = {"product_id": pid, "variant_id": vid, "title": prod["title"], "old_media_id": old,
                     "old_url": old_node["image"]["url"], "old_alt": old_node["alt"], "old_position": order.index(old),
                     "new_media_id": new, "media_order_before": order, "primary": primary}
            if not commit:
                continue
            bdir.mkdir(parents=True, exist_ok=True)
            fname = bdir / f"{pid.split('/')[-1]}_{old.split('/')[-1]}.jpg"
            urllib.request.urlretrieve(old_node["image"]["url"], fname)
            entry["old_file"] = fname.name
            log.append(entry)
            (bdir / "record.json").write_text(json.dumps(log, indent=2))

            if var["media"]["nodes"]:
                r = client.execute(DETACH, {"pid": pid, "vm": [{"variantId": vid, "mediaIds": [old]}]})
                if r["productVariantDetachMedia"]["userErrors"]:
                    raise RuntimeError(r)
            r = client.execute(APPEND, {"pid": pid, "vm": [{"variantId": vid, "mediaIds": [new]}]})
            if r["productVariantAppendMedia"]["userErrors"]:
                raise RuntimeError(r)
            r = client.execute(REORDER, {"pid": pid, "moves": [{"id": new, "newPosition": str(target_pos)}]})
            if r["productReorderMedia"]["mediaUserErrors"]:
                raise RuntimeError(r)
            _wait_job(client, r["productReorderMedia"]["job"])
            r = client.execute(DELETE, {"pid": pid, "ids": [old]})
            if r["productDeleteMedia"]["mediaUserErrors"]:
                raise RuntimeError(r)
            entry["status"] = "done"
            (bdir / "record.json").write_text(json.dumps(log, indent=2))
    finally:
        client.close()
    if commit:
        print(f"\nSwapped {sum(e.get('status') == 'done' for e in log)}/{len(targets)}. Backup: {bdir}")
        print(f"To undo: python promote_product_images.py --rollback {bdir}")


def rollback(bdir: Path) -> None:
    """Re-upload each deleted image, restore its position and variant link."""
    from add_product_images import stage_local_file, CREATE, wait_ready

    log = json.loads((bdir / "record.json").read_text())
    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    try:
        for e in log:
            if e.get("status") != "done":
                continue
            src = stage_local_file(client, bdir / e["old_file"])
            r = client.execute(CREATE, {"id": e["product_id"], "media": [
                {"originalSource": src, "mediaContentType": "IMAGE", "alt": e["old_alt"] or e["title"]}]})
            mid = r["productCreateMedia"]["media"][0]["id"]
            wait_ready(client, e["product_id"], mid)
            client.execute(DETACH, {"pid": e["product_id"], "vm": [{"variantId": e["variant_id"], "mediaIds": [e["new_media_id"]]}]})
            client.execute(APPEND, {"pid": e["product_id"], "vm": [{"variantId": e["variant_id"], "mediaIds": [mid]}]})
            r = client.execute(REORDER, {"pid": e["product_id"], "moves": [{"id": mid, "newPosition": str(e["old_position"])}]})
            _wait_job(client, r["productReorderMedia"]["job"])
            print("restored", e["title"])
    finally:
        client.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("targets", nargs="?", type=Path)
    ap.add_argument("records", nargs="*", type=Path)
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--rollback", type=Path)
    a = ap.parse_args()
    if a.rollback:
        rollback(a.rollback)
    elif a.targets and a.records:
        run(a.targets, a.records, a.commit)
    else:
        ap.error("targets + records, or --rollback")


if __name__ == "__main__":
    main()
