"""Local, timestamped backups of every field a commit is about to change.

A backup captures ONLY the pre-change value of each CSV column this tool
is about to write for each affected product — enough to build a synthetic
"restore" CSV row per product for rollback, using the same diff engine
that validates a normal edited CSV.
"""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path

from catalog_admin.config import DEFAULT_OUTPUT_DIR
from catalog_admin.diff import ProductChangeSet
from catalog_admin.models import ProductRecord

BACKUPS_DIR = DEFAULT_OUTPUT_DIR / "backups"


@dataclass
class ProductBackupEntry:
    product_id: str
    title: str
    old_values: dict[str, str]  # CSV column name -> value before this apply


@dataclass
class Backup:
    backup_id: str
    created_at: str
    store: str
    input_file: str
    entries: list[ProductBackupEntry] = field(default_factory=list)

    def path(self, backups_dir: Path = BACKUPS_DIR) -> Path:
        return backups_dir / f"{self.backup_id}.json"

    def save(self, backups_dir: Path = BACKUPS_DIR) -> Path:
        backups_dir.mkdir(parents=True, exist_ok=True)
        path = self.path(backups_dir)
        path.write_text(json.dumps(asdict(self), indent=2))
        return path

    @classmethod
    def load(cls, backup_id: str, backups_dir: Path = BACKUPS_DIR) -> "Backup":
        path = backups_dir / f"{backup_id}.json"
        if not path.exists():
            raise FileNotFoundError(f"No backup found with id {backup_id!r} at {path}")
        payload = json.loads(path.read_text())
        entries = [ProductBackupEntry(**e) for e in payload["entries"]]
        return cls(
            backup_id=payload["backup_id"],
            created_at=payload["created_at"],
            store=payload["store"],
            input_file=payload["input_file"],
            entries=entries,
        )


def build_entry(changeset: ProductChangeSet, live: ProductRecord) -> ProductBackupEntry:
    live_row = live.to_csv_row()
    old_values: dict[str, str] = {}

    for fc in changeset.field_changes:
        old_values[fc.field] = fc.old_value
    if changeset.tag_change.has_changes:
        old_values["tags"] = live_row["tags"]
    if changeset.collection_change.has_changes:
        old_values["collections"] = live_row["collections"]
    for mc in changeset.metafield_changes:
        old_values[mc.full_key] = mc.old_value

    return ProductBackupEntry(product_id=live.product_id, title=live.title, old_values=old_values)


def new_backup_id() -> str:
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
