"""Append higher-resolution images to products without removing or reordering
existing media (Google Shopping "image too small" fixes).

Plan file: JSON list of {product_id, title, src | file, source_page, size}.
``src`` is a public image URL Shopify downloads; ``file`` is a local image
uploaded first through Shopify's staged uploads.

    python add_product_images.py plan.json                    # dry run
    python add_product_images.py plan.json --commit [--only <product gid>]
    python add_product_images.py --rollback output/backups/product_images_<stamp>.json

Only ``productCreateMedia`` is called (append). Rollback deletes exactly the
media this script created, nothing else. Swapping featured/variant images is a
separate, deliberate step after a human has reviewed the new photos.
"""
from __future__ import annotations

import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.auth import TokenManager
from catalog_admin.config import load_config
from catalog_admin.shopify_client import ShopifyClient

BACKUP_DIR = Path(__file__).parent / "output" / "backups"

MEDIA_QUERY = """
query ProductMedia($id: ID!) {
  product(id: $id) {
    id title handle
    media(first: 50) { nodes { id status ... on MediaImage { image { url width height } } } }
  }
}
"""
CREATE = """
mutation AddImage($id: ID!, $media: [CreateMediaInput!]!) {
  productCreateMedia(productId: $id, media: $media) {
    media { id status }
    mediaUserErrors { field message code }
  }
}
"""
DELETE = """
mutation RemoveImage($id: ID!, $mediaIds: [ID!]!) {
  productDeleteMedia(productId: $id, mediaIds: $mediaIds) {
    deletedMediaIds
    mediaUserErrors { field message code }
  }
}
"""


STAGE = """
mutation Stage($input: [StagedUploadInput!]!) {
  stagedUploadsCreate(input: $input) {
    stagedTargets { url resourceUrl parameters { name value } }
    userErrors { field message }
  }
}
"""


def stage_local_file(client: ShopifyClient, path: Path) -> str:
    """Upload a local image to Shopify's staging bucket; return its resourceUrl."""
    import mimetypes
    import uuid
    import urllib.request

    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    res = client.execute(STAGE, {"input": [{
        "filename": path.name, "mimeType": mime, "resource": "IMAGE", "httpMethod": "POST",
        "fileSize": str(path.stat().st_size),
    }]})["stagedUploadsCreate"]
    if res["userErrors"]:
        raise RuntimeError(res["userErrors"])
    target = res["stagedTargets"][0]
    boundary = uuid.uuid4().hex
    body = b""
    for prm in target["parameters"]:
        body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"{prm['name']}\"\r\n\r\n"
                 f"{prm['value']}\r\n").encode()
    body += (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{path.name}\"\r\n"
             f"Content-Type: {mime}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(target["url"], data=body, method="POST",
                                 headers={"Content-Type": f"multipart/form-data; boundary={boundary}"})
    urllib.request.urlopen(req, timeout=300).read()
    return target["resourceUrl"]


def wait_ready(client: ShopifyClient, product_id: str, media_id: str, timeout: float = 90) -> dict | None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        nodes = client.execute(MEDIA_QUERY, {"id": product_id})["product"]["media"]["nodes"]
        node = next((n for n in nodes if n["id"] == media_id), None)
        if node and node["status"] == "READY":
            return node
        if node and node["status"] == "FAILED":
            return node
        time.sleep(3)
    return None


def run(plan_path: Path, commit: bool, only: str | None) -> None:
    plan = json.loads(plan_path.read_text())
    if only:
        plan = [p for p in plan if p["product_id"] == only]
    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    record = {"created_at": stamp, "items": []}
    backup_path = BACKUP_DIR / f"product_images_{stamp}.json"
    try:
        for item in plan:
            before = client.execute(MEDIA_QUERY, {"id": item["product_id"]})["product"]
            entry = {**item, "handle": before["handle"], "media_before": [n["id"] for n in before["media"]["nodes"]]}
            print(f"{'ADD' if commit else 'would add'} {item['size']:>9} -> {before['title']}")
            if not commit:
                continue
            source = item.get("src") or stage_local_file(client, Path(item["file"]))
            res = client.execute(CREATE, {"id": item["product_id"], "media": [{
                "originalSource": source, "mediaContentType": "IMAGE", "alt": before["title"],
            }]})["productCreateMedia"]
            if res["mediaUserErrors"]:
                entry.update(status="failed", errors=res["mediaUserErrors"])
            else:
                media_id = res["media"][0]["id"]
                node = wait_ready(client, item["product_id"], media_id)
                ok = bool(node and node["status"] == "READY")
                entry.update(media_id=media_id, status="ready" if ok else (node or {}).get("status", "timeout"),
                             final=(node or {}).get("image"))
            record["items"].append(entry)
            BACKUP_DIR.mkdir(parents=True, exist_ok=True)
            backup_path.write_text(json.dumps(record, indent=2))
    finally:
        client.close()
    if commit:
        ok = [e for e in record["items"] if e.get("status") == "ready"]
        print(f"\nAdded: {len(ok)}   Not ready/failed: {len(record['items']) - len(ok)}")
        for e in record["items"]:
            if e.get("status") != "ready":
                print(f"  {e['title']}: {e.get('status')} {e.get('errors', '')}")
        print(f"Record: {backup_path}\nTo undo: python add_product_images.py --rollback {backup_path}")


def rollback(record_path: Path) -> None:
    record = json.loads(record_path.read_text())
    config = load_config()
    client = ShopifyClient(config, TokenManager(config))
    try:
        for e in record["items"]:
            if not e.get("media_id"):
                continue
            res = client.execute(DELETE, {"id": e["product_id"], "mediaIds": [e["media_id"]]})["productDeleteMedia"]
            print(("removed " if not res["mediaUserErrors"] else "FAILED ") + e["title"])
    finally:
        client.close()


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("plan", nargs="?", type=Path)
    ap.add_argument("--commit", action="store_true")
    ap.add_argument("--only")
    ap.add_argument("--rollback", type=Path)
    args = ap.parse_args()
    if args.rollback:
        rollback(args.rollback)
    elif args.plan:
        run(args.plan, args.commit, args.only)
    else:
        ap.error("plan file or --rollback required")


if __name__ == "__main__":
    main()
