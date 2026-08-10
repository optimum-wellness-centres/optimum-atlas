"""Machine-readable run logs for every operation, written to runs/.

Every bulk operation (export, diff, apply, rollback) writes one JSON file
here so there is always a local record of what was planned, what was
attempted, and what Shopify actually reported back — independent of
whatever is printed to the terminal. Never include secrets.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.config import DEFAULT_RUNS_DIR


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def _timestamp_slug() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


@dataclass
class RunLog:
    operation: str
    store: str
    started_at: str = field(default_factory=utc_now_iso)
    input_file: str | None = None
    output_file: str | None = None
    backup_path: str | None = None
    committed: bool = False
    counts: dict[str, int] = field(default_factory=dict)
    validation_errors: list[dict[str, str]] = field(default_factory=list)
    mutation_errors: list[dict[str, str]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def write(self, runs_dir: Path = DEFAULT_RUNS_DIR) -> Path:
        runs_dir.mkdir(parents=True, exist_ok=True)
        path = runs_dir / f"{self.operation}_{_timestamp_slug()}.json"
        path.write_text(json.dumps(asdict(self), indent=2, default=str))
        return path
