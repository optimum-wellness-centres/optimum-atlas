"""CLI-level tests proving the dry-run path never sends a mutation.

Every Shopify call is mocked with respx. If code under test ever issued a
mutation during a dry run, the mutation route simply wouldn't be
registered here and respx would raise — that absence is itself the safety
assertion.
"""
from __future__ import annotations

import json
from pathlib import Path

import httpx
import respx
from typer.testing import CliRunner

from catalog_admin.cli import app

runner = CliRunner()

STORE_DOMAIN = "ommc-test.myshopify.com"
API_VERSION = "2026-07"
GRAPHQL_URL = f"https://{STORE_DOMAIN}/admin/api/{API_VERSION}/graphql.json"
TOKEN_URL = f"https://{STORE_DOMAIN}/admin/oauth/access_token"


def _set_env(monkeypatch, tmp_path: Path) -> None:
    monkeypatch.setenv("SHOPIFY_STORE_DOMAIN", STORE_DOMAIN)
    monkeypatch.setenv("SHOPIFY_CLIENT_ID", "test-client-id")
    monkeypatch.setenv("SHOPIFY_CLIENT_SECRET", "test-client-secret")
    monkeypatch.setenv("SHOPIFY_API_VERSION", API_VERSION)
    # Point the package's on-disk .env lookup somewhere harmless/nonexistent
    # so a real developer .env can never leak into a test run.
    monkeypatch.chdir(tmp_path)


def _token_route():
    return respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(
            200, json={"access_token": "shpat_test", "scope": "write_products", "expires_in": 86399}
        )
    )


def _graphql_side_effect(request: httpx.Request) -> httpx.Response:
    body = json.loads(request.content)
    query = body["query"]

    if "collectionAddProducts" in query or "collectionRemoveProducts" in query:
        raise AssertionError("A mutation was sent during what should be a dry run!")
    if "productUpdate" in query or "tagsAdd" in query or "tagsRemove" in query:
        raise AssertionError("A mutation was sent during what should be a dry run!")
    if "metafieldsSet" in query or "metafieldsDelete" in query:
        raise AssertionError("A mutation was sent during what should be a dry run!")

    if "OMMCCollections" in query:
        return httpx.Response(
            200,
            json={
                "data": {
                    "collections": {
                        "edges": [
                            {
                                "node": {
                                    "id": "gid://shopify/Collection/10",
                                    "title": "Nutrition & Vitality",
                                    "handle": "nutrition-vitality",
                                    "ruleSet": None,
                                }
                            }
                        ],
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                    }
                }
            },
        )

    if "OMMCProductById" in query:
        return httpx.Response(
            200,
            json={
                "data": {
                    "product": {
                        "id": "gid://shopify/Product/1001",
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
                        "collections": {
                            "edges": [
                                {
                                    "node": {
                                        "id": "gid://shopify/Collection/10",
                                        "title": "Nutrition & Vitality",
                                        "ruleSet": None,
                                    }
                                }
                            ]
                        },
                        "variants": {
                            "edges": [
                                {
                                    "node": {
                                        "id": "gid://shopify/ProductVariant/1",
                                        "title": "Default",
                                        "sku": "MAG-120",
                                        "barcode": "",
                                    }
                                }
                            ]
                        },
                        **{
                            f"mf__{ns}__{key}": {"value": ""}
                            for ns, key in [
                                ("supplement", "npn"),
                                ("supplement", "recommended_use"),
                                ("supplement", "medicinal_ingredients"),
                                ("supplement", "non_medicinal_ingredients"),
                                ("supplement", "recommended_dose"),
                                ("supplement", "cautions_warnings"),
                                ("supplement", "allergen_information"),
                                ("supplement", "serving_size"),
                                ("supplement", "servings_per_container"),
                                ("supplement", "testing_certifications"),
                                ("compliance", "regulatory_status"),
                                ("compliance", "regulatory_source"),
                                ("compliance", "last_verified"),
                                ("compliance", "verification_notes"),
                            ]
                        },
                    }
                }
            },
        )

    raise AssertionError(f"Unexpected GraphQL query in test: {query[:120]}")


@respx.mock
def test_apply_dry_run_sends_no_mutations(monkeypatch, tmp_path):
    _set_env(monkeypatch, tmp_path)
    _token_route()
    respx.post(GRAPHQL_URL).mock(side_effect=_graphql_side_effect)

    csv_path = tmp_path / "edit.csv"
    from catalog_admin.models import CSV_COLUMNS

    row = {col: "" for col in CSV_COLUMNS}
    row.update(
        {
            "shopify_product_id": "gid://shopify/Product/1001",
            "title": "Magnesium Glycinate",
            "tags": "magnesium, sleep",  # adds "sleep"
            "shopify_updated_at": "2026-08-01T12:00:00Z",
        }
    )
    import csv as csv_module

    with csv_path.open("w", newline="") as f:
        writer = csv_module.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerow(row)

    result = runner.invoke(app, ["apply", str(csv_path)])
    assert result.exit_code == 0, result.output
    assert "Dry run complete" in result.output
    assert "1 product(s) would be written" in result.output


@respx.mock
def test_doctor_fails_cleanly_without_env(monkeypatch, tmp_path):
    monkeypatch.delenv("SHOPIFY_STORE_DOMAIN", raising=False)
    monkeypatch.delenv("SHOPIFY_CLIENT_ID", raising=False)
    monkeypatch.delenv("SHOPIFY_CLIENT_SECRET", raising=False)
    # load_config() looks for a real .env next to the installed package
    # (an absolute path, deliberately independent of cwd) — redirect that
    # lookup at a directory with no .env so a developer's real local .env
    # can never leak into this test regardless of where pytest is run from.
    monkeypatch.setattr("catalog_admin.config.PACKAGE_DIR", tmp_path)
    monkeypatch.chdir(tmp_path)

    result = runner.invoke(app, ["doctor"])
    assert result.exit_code == 1
    assert "Missing required environment variable" in result.output
