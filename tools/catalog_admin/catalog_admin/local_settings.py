"""Store-specific inputs for individual Atlas maintenance scripts."""

import json
import os
from functools import cache
from pathlib import Path
from typing import Any


@cache
def _load() -> dict[str, Any]:
    default = Path(__file__).resolve().parent.parent / "atlas.local.json"
    path = Path(os.environ.get("ATLAS_SETTINGS", default))
    if not path.is_file():
        if "ATLAS_SETTINGS" in os.environ:
            raise ValueError("ATLAS_SETTINGS must name an existing JSON file.")
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected a JSON object in the Atlas settings file.")
    return data


def setting(name: str) -> Any:
    value = _load().get(name)
    if not value or (isinstance(value, str) and not value.strip()):
        raise ValueError(f"Missing Atlas setting: {name}")
    return value


def shopify_id(resource: str, name: str) -> str:
    """Use only an explicitly supplied numeric ID of the requested resource."""
    number = str(setting(name))
    if not number.isascii() or not number.isdigit() or number.startswith("0"):
        raise ValueError(f"Expected a positive Shopify ID for {name}")
    return f"gid://shopify/{resource}/{number}"


def supplier_rule(title: str, vendor: str) -> bool:
    """Match an optional supplier-only rule by product prefix or vendor."""
    rules = _load().get("supplier_rule") or {}
    prefix = rules.get("title_prefix")
    return bool((prefix and title.startswith(prefix)) or (vendor and vendor == rules.get("vendor")))


def supplier_note_key(title: str, vendor: str) -> str | None:
    """Look up private title exceptions only for the matching vendor."""
    return _load().get("supplier_exceptions", {}).get(vendor, {}).get(title)
