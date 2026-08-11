"""catalog_admin CLI entry point."""
from __future__ import annotations

import csv
import dataclasses
import json
import sys
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

import typer
from rich.console import Console

from catalog_admin import backup as backup_mod
from catalog_admin import collections as collections_mod
from catalog_admin import content_quality
from catalog_admin import diff as diff_mod
from catalog_admin import importer as importer_mod
from catalog_admin import metafields
from catalog_admin import products as products_mod
from catalog_admin.auth import AuthError, TokenManager
from catalog_admin.enrichment.health_canada import LNHPDClient
from catalog_admin.enrichment.pipeline import SKIPPED_PROTECTED, enrich_catalog, summarize_outcomes
from catalog_admin.enrichment.regulatory_matcher import (
    NEEDS_REVIEW,
    NOT_APPLICABLE,
    SUPPLIER_DATA_ONLY,
    VERIFIED,
)
from catalog_admin.config import DEFAULT_OUTPUT_DIR, DEFAULT_RUNS_DIR, Config, ConfigError, load_config
from catalog_admin.csv_io import fetch_live_products_for_rows, read_csv
from catalog_admin.diff import ProductChangeSet
from catalog_admin.exporter import write_csv
from catalog_admin.models import CLEAR_SENTINEL, CSV_COLUMNS, ProductRecord
from catalog_admin.reporting import RunLog, new_run_dir, utc_now_iso
from catalog_admin.shopify_client import ShopifyClient, ShopifyGraphQLError, ShopifyHTTPError

app = typer.Typer(
    help="Internal catalogue-management and enrichment CLI for OMMC.",
    no_args_is_help=True,
)
schema_app = typer.Typer(help="Inspect or create OMMC product metafield definitions.")
app.add_typer(schema_app, name="schema")
enrich_app = typer.Typer(help="Regulatory/LLM enrichment (architecture in place, not yet implemented).")
app.add_typer(enrich_app, name="enrich")

console = Console()
err_console = Console(stderr=True)

REQUIRED_SCOPE = "write_products"

_SHOP_QUERY = """
query OMMCShop {
  shop { name myshopifyDomain }
}
"""

_SCOPES_QUERY = """
query OMMCScopes {
  currentAppInstallation { accessScopes { handle } }
}
"""


@contextmanager
def _client() -> Iterator[ShopifyClient]:
    config = load_config()
    token_manager = TokenManager(config)
    client = ShopifyClient(config, token_manager)
    try:
        yield client
    finally:
        client.close()


def _mask(value: str, keep: int = 4) -> str:
    if len(value) <= keep:
        return "*" * len(value)
    return "*" * (len(value) - keep) + value[-keep:]


@app.command()
def doctor() -> None:
    """Verify environment, auth, connectivity, scopes, schema, and collections.

    Read-only: never creates, modifies, or deletes anything.
    """
    ok = True

    console.print("[bold]catalog_admin doctor[/bold]")

    try:
        config = load_config()
    except ConfigError as exc:
        err_console.print(f"[red]FAIL[/red] Environment configuration: {exc}")
        raise typer.Exit(code=1)

    console.print("[green]OK[/green]   Environment configuration loaded.")
    console.print(f"       store domain   = {config.store_domain}")
    console.print(f"       client id      = {_mask(config.client_id)}")
    console.print(f"       api version    = {config.api_version}")

    token_manager = TokenManager(config)
    try:
        token_manager.get_token()
    except AuthError as exc:
        err_console.print(f"[red]FAIL[/red] Authentication: {exc}")
        raise typer.Exit(code=1)
    console.print("[green]OK[/green]   Authenticated via client-credentials grant.")

    client = ShopifyClient(config, token_manager)
    try:
        try:
            shop_data = client.execute(_SHOP_QUERY)
            shop = shop_data["shop"]
            console.print(
                f"[green]OK[/green]   Store identity confirmed: "
                f"{shop['name']} ({shop['myshopifyDomain']})"
            )
            if shop["myshopifyDomain"] != config.store_domain:
                console.print(
                    f"[yellow]WARN[/yellow] Configured domain {config.store_domain!r} "
                    f"differs from API-reported domain {shop['myshopifyDomain']!r}."
                )
        except (ShopifyGraphQLError, ShopifyHTTPError) as exc:
            err_console.print(f"[red]FAIL[/red] Store identity / connectivity: {exc}")
            raise typer.Exit(code=1)

        try:
            scopes_data = client.execute(_SCOPES_QUERY)
            handles = {
                s["handle"] for s in scopes_data["currentAppInstallation"]["accessScopes"]
            }
            if REQUIRED_SCOPE in handles:
                console.print(
                    f"[green]OK[/green]   Required scope '{REQUIRED_SCOPE}' granted."
                )
            else:
                ok = False
                console.print(
                    f"[red]FAIL[/red] Required scope '{REQUIRED_SCOPE}' NOT granted. "
                    f"Granted scopes: {', '.join(sorted(handles)) or '(none)'}"
                )
        except (ShopifyGraphQLError, ShopifyHTTPError) as exc:
            ok = False
            err_console.print(f"[red]FAIL[/red] Scope check: {exc}")

        try:
            status_rows = metafields.compute_status(client)
            missing = [r for r in status_rows if r.state == metafields.DefinitionState.MISSING]
            differs = [r for r in status_rows if r.state == metafields.DefinitionState.DIFFERS]
            matched = [r for r in status_rows if r.state == metafields.DefinitionState.MATCH]
            console.print(
                f"[{'green' if not missing and not differs else 'yellow'}]"
                f"{'OK' if not missing and not differs else 'WARN'}[/] "
                f"Metafield schema: {len(matched)} match, {len(missing)} missing, "
                f"{len(differs)} differ."
            )
            if missing:
                console.print(
                    "       missing: " + ", ".join(r.spec.full_key for r in missing)
                )
                console.print("       run 'schema create' to create them")
            if differs:
                console.print(
                    "       [yellow]conflicting[/yellow]: "
                    + ", ".join(r.spec.full_key for r in differs)
                )
        except (ShopifyGraphQLError, ShopifyHTTPError) as exc:
            ok = False
            err_console.print(f"[red]FAIL[/red] Metafield schema check: {exc}")

        try:
            collection_map = collections_mod.fetch_collection_map(client)
            manual = collection_map.manual
            console.print(
                f"[green]OK[/green]   Found {len(manual)} manual collection(s) "
                f"({len(collection_map.all)} total including automated)."
            )
            if manual:
                sample = ", ".join(c.title for c in manual[:10])
                more = "..." if len(manual) > 10 else ""
                console.print(f"       {sample}{more}")
            else:
                console.print(
                    "       [yellow]No manual collections found.[/yellow] "
                    "Collection-membership export/import will have nothing to map."
                )
        except (ShopifyGraphQLError, ShopifyHTTPError) as exc:
            ok = False
            err_console.print(f"[red]FAIL[/red] Collection discovery: {exc}")
    finally:
        client.close()

    if ok:
        console.print("\n[bold green]All checks passed.[/bold green]")
    else:
        console.print("\n[bold red]One or more checks failed.[/bold red]")
        raise typer.Exit(code=1)


@app.command()
def export(
    output: Path = typer.Option(
        None,
        "--output",
        "-o",
        help="CSV output path. Defaults to output/catalog_export_<timestamp>.csv",
    ),
    page_size: int = typer.Option(
        products_mod.DEFAULT_PAGE_SIZE, help="Products fetched per GraphQL page."
    ),
    quality_report: bool = typer.Option(
        True,
        help="Also write a content-quality triage report (French copy, weak "
        "descriptions, formatting junk, etc.) alongside the CSV.",
    ),
) -> None:
    """Export the full live catalogue to a clean CSV for LLM/bulk editing."""
    with _client() as client:
        config = load_config()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        if output is None:
            output = DEFAULT_OUTPUT_DIR / f"catalog_export_{stamp}.csv"

        console.print(f"Fetching products from {config.store_domain} ...")
        products = list(products_mod.fetch_all_products(client, page_size=page_size))
        count = write_csv(products, output)

        report_path = None
        flagged_count = 0
        if quality_report:
            flags = [content_quality.analyze_product(p) for p in products]
            flagged_count = sum(1 for f in flags if f.has_any)
            report_path = DEFAULT_OUTPUT_DIR / f"content_quality_{stamp}.txt"
            report_path.write_text(content_quality.build_report(products))

        run_log = RunLog(
            operation="export",
            store=config.store_domain,
            output_file=str(output),
            counts={"products_exported": count, "content_quality_flagged": flagged_count},
        )
        log_path = run_log.write()

    console.print(f"[green]Exported {count} products to {output}[/green]")
    if report_path is not None:
        console.print(
            f"Content-quality triage: {flagged_count} product(s) flagged — see {report_path}"
        )
    console.print(f"Run log: {log_path}")


def _load_and_diff(
    client: ShopifyClient, csv_path: Path
) -> tuple[list[dict[str, str]], dict[str, ProductRecord], diff_mod.DiffResult]:
    rows = read_csv(csv_path)
    console.print(f"Read {len(rows)} row(s) from {csv_path}")
    collection_map = collections_mod.fetch_collection_map(client)
    console.print("Fetching current live state for products referenced in the CSV ...")
    live_products = fetch_live_products_for_rows(client, rows)
    result = diff_mod.compute_diff(rows, collection_map, live_products)
    return rows, live_products, result


@app.command()
def diff(
    csv_path: Path = typer.Argument(..., help="Edited CSV to compare against live Shopify state."),
    detail_report: Path = typer.Option(
        None, "--detail-report", help="Write a full per-product detail report to this path."
    ),
) -> None:
    """Compare an edited CSV against fresh live Shopify data. Never writes anything."""
    if not csv_path.exists():
        err_console.print(f"[red]File not found: {csv_path}[/red]")
        raise typer.Exit(code=1)

    with _client() as client:
        config = load_config()
        _, _, result = _load_and_diff(client, csv_path)

    summary = diff_mod.summarize(result)
    console.print()
    console.print(diff_mod.render_summary(summary))

    if result.validation.errors:
        console.print("\n[bold red]Validation errors (must be resolved before apply):[/bold red]")
        for issue in result.validation.errors:
            console.print(f"  row {issue.row_number} ({issue.product_id}) {issue.field}: {issue.message}")

    if result.validation.warnings:
        console.print("\n[yellow]Warnings:[/yellow]")
        for issue in result.validation.warnings:
            console.print(f"  row {issue.row_number} ({issue.product_id}) {issue.field}: {issue.message}")

    if result.validation.stale_products:
        console.print(
            "\n[yellow]Stale products (live data changed since export — review before applying):[/yellow]"
        )
        for sp in result.validation.stale_products:
            console.print(f"  row {sp.row_number} ({sp.product_id})")

    report_path = detail_report
    if report_path is None and result.changed:
        report_path = DEFAULT_OUTPUT_DIR / f"diff_detail_{datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.txt"
    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(diff_mod.render_detail_report(result))
        console.print(f"\nDetailed report: {report_path}")

    run_log = RunLog(
        operation="diff",
        store=config.store_domain,
        input_file=str(csv_path),
        counts={
            "products_scanned": summary.products_scanned,
            "products_changed": summary.products_changed,
            "validation_errors": summary.validation_errors,
            "stale_products": summary.stale_products,
        },
        validation_errors=[
            {"row": str(i.row_number), "product_id": i.product_id, "field": i.field, "message": i.message}
            for i in result.validation.errors
        ],
    )
    log_path = run_log.write()
    console.print(f"Run log: {log_path}")


def _commit_changesets(
    client: ShopifyClient,
    changesets: list[ProductChangeSet],
    live_products: dict[str, ProductRecord],
    run_id: str,
    run_dir: Path,
    store: str,
    input_file: str,
) -> tuple[backup_mod.Backup, list[importer_mod.MutationResult]]:
    """Back up pre-change values, then write every changeset, into `run_dir`.

    Every artifact from this commit — backup.json, mutation_results.json,
    and (written by the caller) diff.txt / summary.json — lands in the same
    directory, so nothing about what happened has to be pieced together
    from scattered files or inferred from aggregate counts.

    Never partial-skips within a single product: all mutations for a
    product are attempted and every outcome (success or failure) is
    recorded, itemized, not just counted.
    """
    backup = backup_mod.Backup(
        run_id=run_id,
        created_at=utc_now_iso(),
        store=store,
        input_file=input_file,
        entries=[
            backup_mod.build_entry(cs, live_products[cs.product_id]) for cs in changesets
        ],
    )
    backup.save(run_dir)

    all_results: list[importer_mod.MutationResult] = []
    for changeset in changesets:
        all_results.extend(importer_mod.apply_changeset(client, changeset))

    (run_dir / "mutation_results.json").write_text(
        json.dumps([dataclasses.asdict(r) for r in all_results], indent=2)
    )

    return backup, all_results


def _print_mutation_results(results: list[importer_mod.MutationResult]) -> None:
    failures = [r for r in results if not r.success]
    console.print(f"\n{len(results) - len(failures)} mutation(s) succeeded, {len(failures)} failed.")
    for r in failures:
        console.print(f"[red]FAILED[/red] {r.product_id} {r.mutation}: {'; '.join(r.errors)}")


@app.command()
def apply(
    csv_path: Path = typer.Argument(..., help="Edited CSV to apply."),
    commit: bool = typer.Option(
        False, "--commit", help="Actually write to Shopify. Without this, apply only validates and diffs."
    ),
    yes: bool = typer.Option(
        False, "--yes", "-y", help="Skip the interactive confirmation prompt (for scripted runs)."
    ),
    allow_partial: bool = typer.Option(
        False,
        "--allow-partial",
        help="If some rows have validation errors, commit the remaining valid rows instead of aborting entirely.",
    ),
    include_stale: bool = typer.Option(
        False,
        "--include-stale",
        help="Also commit products whose live Shopify data changed since the CSV was exported (dangerous).",
    ),
) -> None:
    """Validate + diff a CSV, then optionally commit the changes to Shopify.

    Defaults to dry-run: without --commit, this only validates and prints the
    diff, identically to 'diff'. Nothing is ever written without --commit AND
    (interactive confirmation OR --yes).
    """
    if not csv_path.exists():
        err_console.print(f"[red]File not found: {csv_path}[/red]")
        raise typer.Exit(code=1)

    with _client() as client:
        config = load_config()
        rows, live_products, result = _load_and_diff(client, csv_path)

        summary = diff_mod.summarize(result)
        console.print()
        console.print(diff_mod.render_summary(summary))

        if result.validation.errors:
            console.print("\n[bold red]Validation errors:[/bold red]")
            for issue in result.validation.errors:
                console.print(f"  row {issue.row_number} ({issue.product_id}) {issue.field}: {issue.message}")
            if not allow_partial:
                err_console.print(
                    "\n[bold red]Aborting: validation errors present. Fix them, or re-run with "
                    "--allow-partial to commit only the valid rows.[/bold red]"
                )
                raise typer.Exit(code=1)
            console.print(
                "\n[yellow]--allow-partial set: rows with validation errors will be skipped, "
                "not committed.[/yellow]"
            )

        error_rows = {i.row_number for i in result.validation.errors}
        stale_rows = {s.row_number for s in result.validation.stale_products}
        if stale_rows and not include_stale:
            console.print(
                f"\n[yellow]{len(stale_rows)} product(s) changed on Shopify since export — "
                "skipping them (use --include-stale to override).[/yellow]"
            )

        committable = [
            cs
            for cs in result.changed
            if cs.row_number not in error_rows
            and (include_stale or cs.row_number not in stale_rows)
        ]

        if not commit:
            console.print(
                f"\n[bold]Dry run complete.[/bold] {len(committable)} product(s) would be written. "
                "Re-run with --commit to apply."
            )
            RunLog(
                operation="apply",
                store=config.store_domain,
                input_file=str(csv_path),
                committed=False,
                counts={"would_write": len(committable)},
            ).write()
            return

        if not committable:
            console.print("\nNothing committable — nothing to do.")
            return

        console.print(f"\n[bold]{len(committable)} product(s) will be written to Shopify.[/bold]")
        if not yes:
            proceed = typer.confirm("Proceed?", default=False)
            if not proceed:
                console.print("Aborted; nothing written.")
                raise typer.Exit(code=1)

        run_id, run_dir = new_run_dir("apply")
        (run_dir / "diff.txt").write_text(diff_mod.render_detail_report(result))

        backup, mutation_results = _commit_changesets(
            client, committable, live_products, run_id, run_dir, config.store_domain, str(csv_path)
        )
        _print_mutation_results(mutation_results)

        failures = [r for r in mutation_results if not r.success]
        run_log = RunLog(
            operation="apply",
            store=config.store_domain,
            input_file=str(csv_path),
            backup_path=str(run_dir / "backup.json"),
            committed=True,
            counts={
                "products_committed": len(committable),
                "mutations_succeeded": len(mutation_results) - len(failures),
                "mutations_failed": len(failures),
                "skipped_stale": len(stale_rows) if not include_stale else 0,
                "skipped_invalid": len(error_rows),
            },
            mutation_errors=[
                {"product_id": r.product_id, "mutation": r.mutation, "error": "; ".join(r.errors)}
                for r in failures
            ],
        )
        run_log.write_to(run_dir / "summary.json")

        console.print(f"\n[bold]Run directory: {run_dir}[/bold]  (backup, diff, and mutation results)")
        console.print(f"To undo this run: python -m catalog_admin rollback {run_id}")

        if failures:
            raise typer.Exit(code=1)


@app.command()
def rollback(
    run_id: str = typer.Argument(
        ..., help="Run ID to restore, e.g. apply_20260810T191500Z (printed after a commit)."
    ),
    commit: bool = typer.Option(False, "--commit", help="Actually write the rollback. Defaults to dry-run."),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip the interactive confirmation prompt."),
) -> None:
    """Restore the pre-change values recorded in a run's backup. Dry-run by default.

    Reads runs/<run_id>/backup.json, then re-diffs it against FRESH live
    state before proposing anything — it never assumes the original commit's
    mutations all succeeded; if a product was never actually changed (e.g.
    its mutation failed), the fresh diff naturally finds nothing to restore
    for it.
    """
    source_run_dir = DEFAULT_RUNS_DIR / run_id
    try:
        loaded = backup_mod.Backup.load(source_run_dir)
    except FileNotFoundError as exc:
        err_console.print(f"[red]{exc}[/red]")
        raise typer.Exit(code=1)

    # A blank cell means "leave unchanged" everywhere in this tool, so a
    # recorded old_value of "" (the field was empty pre-commit) must become
    # the explicit __CLEAR__ sentinel here — otherwise it would silently be
    # read as "nothing to restore" instead of "restore it to empty".
    def _restore_value(value: str) -> str:
        return CLEAR_SENTINEL if value == "" else value

    synthetic_rows = [
        {
            **{col: "" for col in CSV_COLUMNS},
            "shopify_product_id": entry.product_id,
            **{k: _restore_value(v) for k, v in entry.old_values.items()},
        }
        for entry in loaded.entries
    ]

    with _client() as client:
        config = load_config()
        collection_map = collections_mod.fetch_collection_map(client)
        live_products = fetch_live_products_for_rows(client, synthetic_rows)
        result = diff_mod.compute_diff(synthetic_rows, collection_map, live_products)

        summary = diff_mod.summarize(result)
        console.print(f"Rollback of {run_id} ({len(loaded.entries)} product(s) recorded)\n")
        console.print(diff_mod.render_summary(summary))

        if result.validation.errors:
            console.print("\n[bold red]Cannot roll back cleanly — validation errors:[/bold red]")
            for issue in result.validation.errors:
                console.print(f"  row {issue.row_number} ({issue.product_id}) {issue.field}: {issue.message}")
            raise typer.Exit(code=1)

        committable = result.changed
        if not commit:
            console.print(
                f"\n[bold]Dry run complete.[/bold] {len(committable)} product(s) would be restored. "
                "Re-run with --commit to apply."
            )
            return

        if not committable:
            console.print("\nNothing to restore — live state already matches the backup.")
            return

        console.print(f"\n[bold]{len(committable)} product(s) will be restored.[/bold]")
        if not yes:
            proceed = typer.confirm("Proceed?", default=False)
            if not proceed:
                console.print("Aborted; nothing written.")
                raise typer.Exit(code=1)

        new_run_id, new_dir = new_run_dir("rollback")
        (new_dir / "diff.txt").write_text(diff_mod.render_detail_report(result))

        new_backup, mutation_results = _commit_changesets(
            client, committable, live_products, new_run_id, new_dir,
            config.store_domain, f"rollback:{run_id}",
        )
        _print_mutation_results(mutation_results)

        failures = [r for r in mutation_results if not r.success]
        RunLog(
            operation="rollback",
            store=config.store_domain,
            input_file=f"rollback:{run_id}",
            backup_path=str(new_dir / "backup.json"),
            committed=True,
            counts={
                "products_restored": len(committable),
                "mutations_succeeded": len(mutation_results) - len(failures),
                "mutations_failed": len(failures),
            },
            mutation_errors=[
                {"product_id": r.product_id, "mutation": r.mutation, "error": "; ".join(r.errors)}
                for r in failures
            ],
        ).write_to(new_dir / "summary.json")

        console.print(f"\n[bold]Run directory: {new_dir}[/bold]  (pre-rollback state is itself backed up here)")

        if failures:
            raise typer.Exit(code=1)


@schema_app.command("status")
def schema_status() -> None:
    """Compare live PRODUCT metafield definitions against the OMMC schema."""
    with _client() as client:
        rows = metafields.compute_status(client)

    for row in rows:
        if row.state == metafields.DefinitionState.MATCH:
            console.print(f"[green]MATCH[/green]    {row.spec.full_key}")
        elif row.state == metafields.DefinitionState.MISSING:
            console.print(f"[yellow]MISSING[/yellow]  {row.spec.full_key}")
        else:
            console.print(f"[red]DIFFERS[/red]   {row.spec.full_key}")
            for note in row.diff_notes:
                console.print(f"           - {note}")

    missing = sum(1 for r in rows if r.state == metafields.DefinitionState.MISSING)
    differs = sum(1 for r in rows if r.state == metafields.DefinitionState.DIFFERS)
    console.print(
        f"\n{len(rows) - missing - differs} match, {missing} missing, {differs} differ."
    )
    if differs:
        console.print(
            "[yellow]Definitions that differ are NOT modified automatically. "
            "Resolve conflicts manually in Shopify Admin, or change the schema "
            "here to match, then re-run.[/yellow]"
        )
    if missing:
        console.print("Run 'python -m catalog_admin schema create' to create missing definitions.")


@schema_app.command("create")
def schema_create() -> None:
    """Idempotently create missing OMMC PRODUCT metafield definitions.

    Never modifies or deletes an existing definition. If an existing
    definition has the same namespace/key but an incompatible type, it is
    reported and left untouched.
    """
    with _client() as client:
        results = metafields.create_missing_definitions(client)

    if not results:
        console.print("Nothing to create — all definitions already exist.")
        return

    failures = [r for r in results if not r.created]
    for result in results:
        if result.created:
            console.print(f"[green]CREATED[/green] {result.spec.full_key}")
        else:
            console.print(f"[red]FAILED[/red]  {result.spec.full_key}: {result.error}")

    if failures:
        raise typer.Exit(code=1)


@enrich_app.command("regulatory")
def enrich_regulatory(
    output: Path = typer.Option(
        None, "--output", "-o",
        help="Proposal CSV output path. Defaults to output/regulatory_enrichment_<timestamp>.csv",
    ),
    page_size: int = typer.Option(
        products_mod.DEFAULT_PAGE_SIZE, help="Products fetched per GraphQL page."
    ),
) -> None:
    """Scan the live catalogue and propose Health Canada regulatory data.

    Read-only with respect to Shopify — writes a proposal CSV in the same
    shape 'export' produces (only the supplement.*/compliance.* columns are
    ever populated; everything else is blank/unchanged). Nothing is written
    to Shopify by this command. Review the output, then run 'diff' and
    'apply' on it like any edited CSV.

    Only products classified as likely supplements/NHPs are looked up.
    Only an exact NPN match (from an existing supplement.npn value, or one
    found in the product's own description text) can produce a "Verified"
    result — Health Canada's public API has no name/brand search, so a
    product with no discoverable NPN is marked "Needs review", never guessed.
    """
    with _client() as client:
        config = load_config()
        console.print(f"Fetching products from {config.store_domain} ...")
        products = list(products_mod.fetch_all_products(client, page_size=page_size))

    console.print(f"Looking up Health Canada regulatory data for likely supplements ...")
    with LNHPDClient() as hc_client:
        rows, outcomes = enrich_catalog(products, hc_client)

    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    if output is None:
        output = DEFAULT_OUTPUT_DIR / f"regulatory_enrichment_{stamp}.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)

    counts = summarize_outcomes(outcomes)
    console.print(f"\n[bold]{len(products)} products scanned[/bold]")
    for status in (VERIFIED, NEEDS_REVIEW, NOT_APPLICABLE, SUPPLIER_DATA_ONLY, SKIPPED_PROTECTED):
        console.print(f"  {status}: {counts.get(status, 0)}")

    needs_review = [o for o in outcomes if o.status == NEEDS_REVIEW]
    if needs_review:
        console.print(f"\n[yellow]{len(needs_review)} product(s) need manual review:[/yellow]")
        for o in needs_review[:20]:
            console.print(f"  {o.title} ({o.product_id}): {o.note}")
        if len(needs_review) > 20:
            console.print(f"  ... and {len(needs_review) - 20} more (see the CSV)")

    RunLog(
        operation="enrich_regulatory",
        store=config.store_domain,
        output_file=str(output),
        counts={"products_scanned": len(products), **counts},
    ).write()

    console.print(f"\n[bold]Proposal CSV: {output}[/bold]")
    console.print(
        "Nothing has been written to Shopify. Review the CSV (especially any "
        "'Needs review' rows), then run:\n"
        f"  python -m catalog_admin diff {output}\n"
        f"  python -m catalog_admin apply {output} --commit"
    )


def main() -> None:
    app()


if __name__ == "__main__":
    main()
