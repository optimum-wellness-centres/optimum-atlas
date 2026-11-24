"""Re-render a low-resolution product photo at high resolution with Gemini.

Used only when no real higher-resolution photo exists online. The output is a
faithful re-creation of the reference photo (same product, colour, markings),
not a new design; every result must be human-reviewed before it is promoted
to a product's main or variant image.

    python generate_product_image.py --ref small.jpg [--detail big_other_colour.jpg] \
        --describe "a green Velocity lacrosse/massage ball" --out out.png

Reads GEMINI_API_KEY from tools/catalog_admin/.env (never printed).
"""
from __future__ import annotations

import argparse
import base64
import json
import mimetypes
import urllib.request
from pathlib import Path

MODEL = "gemini-3-pro-image"
ENV = Path(__file__).parent / ".env"

PROMPT = (
    "Re-create the FIRST image as a high-resolution, professional e-commerce product photo of {describe}. "
    "Keep the product identical to the first image: same shape, proportions, colour, materials and any "
    "embossed or printed markings, positioned the same way. {detail}"
    "Pure white background, soft natural shadow, sharp focus, centred, square framing with comfortable margin. "
    "Do not add, remove, invent or alter any text, logos, labels, props or people."
)
DETAIL = (
    "The SECOND image shows the same product model in a different colour at higher resolution; use it only "
    "to recover fine surface detail and lettering, but keep the colour of the first image. "
)


def _key() -> str:
    for line in ENV.read_text().splitlines():
        if line.strip().startswith("GEMINI_API_KEY="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
    raise SystemExit("GEMINI_API_KEY not found in .env")


def _part(path: Path) -> dict:
    mime = mimetypes.guess_type(path.name)[0] or "image/jpeg"
    return {"inline_data": {"mime_type": mime, "data": base64.b64encode(path.read_bytes()).decode()}}


def generate(ref: Path, describe: str, out: Path, detail: Path | None = None) -> Path:
    parts = [{"text": PROMPT.format(describe=describe, detail=DETAIL if detail else "")}, _part(ref)]
    if detail:
        parts.append(_part(detail))
    body = {
        "contents": [{"parts": parts}],
        "generationConfig": {
            "responseModalities": ["IMAGE"],
            "imageConfig": {"aspectRatio": "1:1", "imageSize": "4K"},
        },
    }
    req = urllib.request.Request(
        f"https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json", "x-goog-api-key": _key()},
    )
    resp = json.loads(urllib.request.urlopen(req, timeout=300).read())
    for cand in resp.get("candidates", []):
        for part in cand.get("content", {}).get("parts", []):
            data = part.get("inlineData") or part.get("inline_data")
            if data:
                out.write_bytes(base64.b64decode(data["data"]))
                return out
    raise SystemExit(f"No image returned: {json.dumps(resp)[:500]}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--ref", type=Path, required=True)
    ap.add_argument("--detail", type=Path)
    ap.add_argument("--describe", required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()
    print(generate(a.ref, a.describe, a.out, a.detail))


if __name__ == "__main__":
    main()
