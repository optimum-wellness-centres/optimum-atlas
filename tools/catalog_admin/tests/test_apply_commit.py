"""End-to-end (mocked) test of the commit + backup + rollback pipeline.

Proves the safety properties the backup/rollback system is supposed to
guarantee: a committed apply writes backup.json, diff.txt, and an itemized
mutation_results.json into one runs/<run_id>/ directory, and rollback reads
that same directory back and re-diffs against fresh live state rather than
assuming anything.

These tests write into the real local runs/ directory (there is no
dependency-injectable override for it — see reporting.new_run_dir), so each
test removes the directories it creates in a finally block.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

import httpx
import pytest
import respx
from typer.testing import CliRunner

from catalog_admin.cli import app
from catalog_admin.config import DEFAULT_RUNS_DIR
from catalog_admin.models import CSV_COLUMNS

runner = CliRunner()


@pytest.fixture
def clean_run_dirs():
    """Remove any apply_*/rollback_* directories a test creates in the real
    runs/ dir, even if the test fails partway through — snapshotting
    before/after (rather than manually tracking what to delete) means
    cleanup can't be skipped by an assertion failing before a tracking line
    is reached.
    """
    before = set(DEFAULT_RUNS_DIR.glob("apply_*")) | set(DEFAULT_RUNS_DIR.glob("rollback_*"))
    yield
    after = set(DEFAULT_RUNS_DIR.glob("apply_*")) | set(DEFAULT_RUNS_DIR.glob("rollback_*"))
    for d in after - before:
        shutil.rmtree(d, ignore_errors=True)

STORE_DOMAIN = "ommc-test.myshopify.com"
API_VERSION = "2026-07"
GRAPHQL_URL = f"https://{STORE_DOMAIN}/admin/api/{API_VERSION}/graphql.json"
TOKEN_URL = f"https://{STORE_DOMAIN}/admin/oauth/access_token"
PRODUCT_ID = "gid://shopify/Product/1001"


def _set_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SHOPIFY_STORE_DOMAIN", STORE_DOMAIN)
    monkeypatch.setenv("SHOPIFY_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("SHOPIFY_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("SHOPIFY_API_VERSION", API_VERSION)
    monkeypatch.chdir(tmp_path)


def _token_route():
    return respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(
            200, json={"access_token": "shpat_test", "scope": "write_products", "expires_in": 86399}
        )
    )


def _product_node(serving_size_value: str) -> dict:
    return {
        "id": PRODUCT_ID,
        "handle": "magnesium-glycinate",
        "title": "Magnesium Glycinate",
        "vendor": "Metagenics",
        "productType": "Supplement",
        "status": "ACTIVE",
        "descriptionHtml": "<p>Original.</p>",
        "tags": ["magnesium"],
        "updatedAt": "2026-08-01T12:00:00Z",
        "seo": {"title": "", "description": ""},
        "category": None,
        "collections": {"edges": []},
        "variants": {
            "edges": [
                {"node": {"id": "gid://shopify/ProductVariant/1", "title": "Default", "sku": "MAG-120", "barcode": ""}}
            ]
        },
        **{
            f"mf__{ns}__{key}": {"value": serving_size_value if key == "serving_size" else ""}
            for ns, key in [
                ("supplement", "npn"), ("supplement", "recommended_use"),
                ("supplement", "medicinal_ingredients"), ("supplement", "non_medicinal_ingredients"),
                ("supplement", "recommended_dose"), ("supplement", "cautions_warnings"),
                ("supplement", "allergen_information"), ("supplement", "serving_size"),
                ("supplement", "servings_per_container"), ("supplement", "testing_certifications"),
                ("compliance", "regulatory_status"), ("compliance", "regulatory_source"),
                ("compliance", "last_verified"), ("compliance", "verification_notes"),
            ]
        },
    }


def _make_router(current_value_holder: dict):
    """current_value_holder['value'] simulates the live serving_size, mutated
    when the mock metafieldsSet mutation is hit, so the fresh diff rollback
    performs afterward reflects the (mocked) post-commit live state.
    """

    def side_effect(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        query = body["query"]

        if "OMMCCollections" in query:
            return httpx.Response(
                200, json={"data": {"collections": {"edges": [], "pageInfo": {"hasNextPage": False, "endCursor": None}}}}
            )
        if "OMMCProductById" in query:
            return httpx.Response(
                200, json={"data": {"product": _product_node(current_value_holder["value"])}}
            )
        if "metafieldsSet" in query:
            new_value = body["variables"]["metafields"][0]["value"]
            current_value_holder["value"] = new_value
            return httpx.Response(
                200,
                json={"data": {"metafieldsSet": {"metafields": [{"id": "gid://shopify/Metafield/1"}], "userErrors": []}}},
            )
        if "metafieldsDelete" in query:
            current_value_holder["value"] = ""
            return httpx.Response(
                200, json={"data": {"metafieldsDelete": {"deletedMetafields": [], "userErrors": []}}}
            )
        raise AssertionError(f"Unexpected query: {query[:150]}")

    return side_effect


def _write_csv(tmp_path: Path, **overrides: str) -> Path:
    row = {col: "" for col in CSV_COLUMNS}
    row.update({"shopify_product_id": PRODUCT_ID, "title": "Magnesium Glycinate"})
    row.update(overrides)
    csv_path = tmp_path / "edit.csv"
    import csv as csv_module

    with csv_path.open("w", newline="") as f:
        writer = csv_module.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerow(row)
    return csv_path


@respx.mock
def test_commit_writes_unified_run_directory_and_rollback_restores(monkeypatch, tmp_path, clean_run_dirs):
    _set_env(monkeypatch, tmp_path)
    _token_route()
    live_value = {"value": ""}  # starts unset
    respx.post(GRAPHQL_URL).mock(side_effect=_make_router(live_value))

    csv_path = _write_csv(tmp_path, **{
        "supplement.serving_size": "2 capsules",
        "shopify_updated_at": "2026-08-01T12:00:00Z",
    })

    result = runner.invoke(app, ["apply", str(csv_path), "--commit", "--yes"])
    assert result.exit_code == 0, result.output
    assert live_value["value"] == "2 capsules"  # the mocked mutation actually "wrote" it

    run_dirs = sorted(DEFAULT_RUNS_DIR.glob("apply_*"))
    assert run_dirs, "expected a runs/apply_<id>/ directory to be created"
    run_dir = run_dirs[-1]

    assert (run_dir / "backup.json").exists()
    assert (run_dir / "diff.txt").exists()
    assert (run_dir / "mutation_results.json").exists()
    assert (run_dir / "summary.json").exists()

    backup = json.loads((run_dir / "backup.json").read_text())
    assert backup["entries"][0]["old_values"]["supplement.serving_size"] == ""

    mutation_results = json.loads((run_dir / "mutation_results.json").read_text())
    assert len(mutation_results) == 1
    assert mutation_results[0]["success"] is True
    assert mutation_results[0]["mutation"] == "metafieldsSet"

    run_id = run_dir.name
    rollback_result = runner.invoke(app, ["rollback", run_id, "--commit", "--yes"])
    assert rollback_result.exit_code == 0, rollback_result.output
    assert live_value["value"] == ""  # restored to the pre-commit value

    rollback_dirs = sorted(DEFAULT_RUNS_DIR.glob("rollback_*"))
    assert rollback_dirs
    assert (rollback_dirs[-1] / "backup.json").exists()
    rb_mutation_results = json.loads((rollback_dirs[-1] / "mutation_results.json").read_text())
    assert rb_mutation_results[0]["success"] is True


@respx.mock
def test_rollback_dry_run_does_not_write(monkeypatch, tmp_path, clean_run_dirs):
    _set_env(monkeypatch, tmp_path)
    _token_route()
    live_value = {"value": "2 capsules"}
    respx.post(GRAPHQL_URL).mock(side_effect=_make_router(live_value))

    csv_path = _write_csv(tmp_path, **{
        "supplement.serving_size": "1 capsule",
        "shopify_updated_at": "2026-08-01T12:00:00Z",
    })
    result = runner.invoke(app, ["apply", str(csv_path), "--commit", "--yes"])
    assert result.exit_code == 0, result.output
    run_dir = sorted(DEFAULT_RUNS_DIR.glob("apply_*"))[-1]
    assert live_value["value"] == "1 capsule"

    before_rollback_dirs = set(DEFAULT_RUNS_DIR.glob("rollback_*"))
    dry = runner.invoke(app, ["rollback", run_dir.name])  # no --commit
    assert dry.exit_code == 0, dry.output
    assert "Dry run complete" in dry.output
    assert live_value["value"] == "1 capsule"  # unchanged
    after_rollback_dirs = set(DEFAULT_RUNS_DIR.glob("rollback_*"))
    assert before_rollback_dirs == after_rollback_dirs  # no new rollback run dir created
