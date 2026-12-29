# catalog_admin

Internal catalogue-management and enrichment CLI for the OMMC Shopify store
(`optimum-mind-movement...myshopify.com`). Replaces Matrixify and ad hoc CSV
workflows for bulk-editing the product catalogue with an LLM, while treating
Shopify Collective supplier data as protected and never touching it.

This is a back-office tool for a store OMMC owns — not a public Shopify app,
not listed on the App Store.

## What it does

1. Exports the full product catalogue to a clean CSV, including manual
   collection membership and OMMC's supplement/regulatory metafields.
2. Lets you (or an LLM) edit that CSV: descriptions, titles, tags,
   collections, SEO, and regulatory fields.
3. Diffs the edited CSV against **fresh** live Shopify data and shows
   exactly what would change, before anything is written.
4. Applies only the intended changes via the GraphQL Admin API, with a
   mandatory dry-run default, automatic backups before every write, and a
   rollback path.
5. Enriches known supplement products from Health Canada's live LNHPD API,
   while keeping uncertain products in a conservative manual-review queue.

## What it will never touch

Inventory, inventory policy, cost, price, compare-at price, variant
options/IDs, SKU, barcode, fulfillment/shipping info, product media, HS
codes, country of origin, weight, or anything about how Shopify Collective
syncs a product. These are read for identification only. If you need to
manage any of these, that's a deliberate future extension, not an oversight.

The only fields this tool ever writes are: product title, description
(HTML), product type, tags, SEO title/description, the 14 OMMC
`supplement.*`/`compliance.*` metafields, and **manual** collection
membership (never smart/automated collections — those are rule-based and
this tool refuses to touch them).

## Environment setup

Requires Python 3.11+.

```bash
cd tools/catalog_admin
python3 -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
```

## Shopify Dev Dashboard setup (do this manually)

This tool authenticates as a custom app you create for OMMC's own store,
using Shopify's client-credentials grant — the officially recommended
method for a trusted, server-to-server integration owned by the same
organization that owns the store. No token ever needs to be copy-pasted by
hand, and none expire without the tool automatically requesting a new one.

1. Go to the [Shopify Dev Dashboard](https://dev.shopify.com/dashboard) and
   create a new app (or use one you've already created for this project).
2. Open the app's **Versions** tab. Under **Access**, add the
   `write_products` scope. Click **Release**.
   - `write_products` covers Product, ProductVariant, **Collection**, and
     product metafield definitions/values — everything this tool needs.
     No customer/order/payment scope is requested.
3. From the app's **Home**, click **Install app**, select the OMMC store,
   and install it.
4. Open the app's **Settings** tab and copy the **Client ID** and
   **Client secret**. These go in your local `.env` (next step) — never in
   chat, never in source control.

## `.env` configuration

```bash
cp .env.example .env
```

Edit `.env`:

```
SHOPIFY_STORE_DOMAIN=your-store.myshopify.com
SHOPIFY_CLIENT_ID=...
SHOPIFY_CLIENT_SECRET=...
SHOPIFY_API_VERSION=2026-07
```

`.env` is gitignored. The tool auto-refreshes its access token (client-
credentials tokens last 24h) — you never need to touch this again once set.

## Running `doctor`

```bash
python -m catalog_admin doctor
```

Read-only. Verifies: env config present, authentication succeeds, store
identity, granted scopes (specifically `write_products`), API
connectivity/version, OMMC metafield schema status, and that manual
collections can be discovered. Never creates, modifies, or deletes
anything. Run this first, and any time something seems off.

## Metafield schema

```bash
python -m catalog_admin schema status   # compare live definitions to the OMMC schema
python -m catalog_admin schema create   # idempotently create missing definitions
```

All 14 definitions (`supplement.npn`, `supplement.recommended_use`, …,
`compliance.regulatory_status`, `compliance.regulatory_source`,
`compliance.last_verified`, `compliance.verification_notes`) are ordinary
**merchant-owned** metafield definitions — they stay visible and editable
in Shopify Admin even if this tool is never run again. `schema create`
never modifies or deletes an existing definition; if one already exists
with an incompatible type, it's reported as a conflict requiring an
explicit manual migration, not auto-fixed.

`supplement.*` fields are storefront-readable (for future theme display);
`compliance.*` fields are internal only (`storefront: NONE`) and never
exposed to the Storefront API.

## Exporting

```bash
python -m catalog_admin export
python -m catalog_admin export --output my_catalog.csv --page-size 25
```

Writes a UTF-8 CSV, one row per product, to `output/catalog_export_<timestamp>.csv`
by default, plus a companion `content_quality_<timestamp>.txt` triage report
(pass `--no-quality-report` to skip it) and a run log in `runs/`.

### Editable columns (safe to change; these are what get written back)

`title`, `product_type`, `description_html`, `tags`, `collections`,
`seo_title`, `seo_description`, and all 14 `supplement.*`/`compliance.*`
metafield columns.

### Read-only / reference columns (never written back — for identification and context)

`shopify_product_id`, `handle`, `vendor`, `status`, `is_collective`,
`description_text`, `sku_reference`, `barcode_reference`,
`variant_reference`, `variant_regulatory_caution`, `category`,
`shopify_updated_at`, `editable_fields_hash`.

**If you edit any of these in the CSV, validation now fails that row** —
it's reported both as a protected-field change (in the diff summary's
dedicated count) and as a blocking error, so it can never be silently
written or silently ignored.

- `is_collective`: `true` if the product carries the "Shopify Collective"
  tag — the best available signal (Shopify's API has no dedicated field for
  this as of 2026-07). Informational only; doesn't change how this tool
  behaves, since supplier-controlled fields are already never written
  regardless of source.
- `variant_regulatory_caution`: non-empty when variants likely differ by
  flavour or strength/dose (not just pack size) — a warning that one
  product-level `supplement.*`/`compliance.*` record may not apply
  uniformly to every variant. Purely a hint for review; nothing enforces it.
- `editable_fields_hash`: a hash of only the editable columns' live values
  at export time, used alongside `shopify_updated_at` for stale-export
  detection (see below) — a Collective inventory/price sync that bumps
  `updatedAt` but touches no editable field won't false-positive as stale.

`collections` lists only **manual** collections, pipe-separated:
`Shop All Products | Nutrition & Vitality | Cognitive Health`. Smart/
automated collections are deliberately excluded — their membership is
rule-based and this tool cannot and will not edit it.

### Content-quality triage report

`content_quality_<timestamp>.txt` flags products worth an LLM's attention:
possibly French/bilingual copy, very short descriptions, boilerplate
placeholder text, formatting junk (pasted Word/HTML-document artifacts),
obvious serving-size-vs-dose inconsistencies, and the same
variant-formulation caution as above. It's a triage aid only — heuristic,
non-blocking, and separate from the main CSV so the CSV itself stays a
plain product-per-row file rather than growing a review-workflow schema.

## Blank vs. explicit clear

**A blank cell always means "leave this field unchanged."** It is never
interpreted as "delete this value" — this applies uniformly to every
editable column (plain fields, tags, collections, and metafields).

To explicitly clear/remove a value, put exactly `__CLEAR__` in the cell.
For `tags`/`collections`, `__CLEAR__` means "remove all current tags" /
"remove from every manual collection currently listed" respectively.

## Diffing

```bash
python -m catalog_admin diff edited_products.csv
python -m catalog_admin diff edited_products.csv --detail-report review.txt
```

Fetches **fresh** live data for every product referenced in the CSV (not
the export snapshot) and compares against it. Prints a summary (counts of
title/description/SEO/tag/collection/metafield changes, protected-field
changes, stale products, and validation errors) plus a detailed per-product
report, written to `output/diff_detail_<timestamp>.txt` by default. Never
writes to Shopify.

Validation checks (all run before any write is even considered): duplicate
product IDs, malformed/nonexistent product IDs, unknown or non-manual
collection names, invalid NPN (must be exactly 8 digits), invalid URLs,
invalid dates, invalid regulatory status values, title-length limits,
malformed HTML in `description_html` (mismatched/unclosed tags — not full
HTML5 validity, Shopify tolerates plenty of loose markup), and any attempted
change to a protected/read-only reference column.

**Staleness**: each row's `shopify_updated_at` (recorded at export time) is
compared against the product's current live `updatedAt`, **and** its
`editable_fields_hash` is recomputed from fresh live data and compared
against the CSV's recorded hash. Either mismatch flags the product as
stale — something changed on Shopify since this CSV was exported, so
blindly applying the CSV's edits risks clobbering a newer change. Stale
products are excluded from commits by default.

## Applying

```bash
python -m catalog_admin apply edited_products.csv              # dry run (default) — validates + diffs only
python -m catalog_admin apply edited_products.csv --commit      # actually writes, after a confirmation prompt
python -m catalog_admin apply edited_products.csv --commit -y   # skip the interactive prompt (scripted runs)
```

`apply` without `--commit` behaves exactly like `diff` — it is impossible
to write to Shopify by accident. `--commit` still requires an interactive
"Proceed?" confirmation unless `-y`/`--yes` is also passed.

By default, if **any** row has a validation error, the entire run is
aborted before any write — an all-or-safe default. Pass `--allow-partial`
to instead commit every valid row and skip only the problem rows (which
are always reported). Stale products are always skipped unless
`--include-stale` is explicitly passed.

Tags and collections are applied as **additions/removals relative to
current live state**, never a blind full-list replace — editing one
collection in the CSV will never accidentally strip an unrelated one.
Metafields are only written if their value actually changed.

## Backups and logs

Before every committed write, a JSON backup capturing the pre-change value
of every field about to be touched is saved to
`output/backups/<backup-id>.json` (`<backup-id>` is a UTC timestamp, e.g.
`20260810T191500Z`, printed after the run). Every operation (`export`,
`diff`, `apply`, `rollback`) also writes a machine-readable run log to
`runs/`, recording timestamp, operation, store, input file, backup
reference, counts, and any Shopify `userErrors` — secrets are never
logged.

## Rollback

```bash
python -m catalog_admin rollback 20260810T191500Z              # dry run — shows what would be restored
python -m catalog_admin rollback 20260810T191500Z --commit     # actually restores
```

Restores only the specific fields recorded in that backup (nothing else),
by re-running the exact same diff → validate → confirm → write path used by
`apply` — including its own fresh backup taken before it writes, so a
rollback is itself always undoable.

## Common failure modes

- **`doctor` fails on "Required scope not granted"**: the app's Versions
  tab in the Dev Dashboard doesn't have `write_products` released, or it
  was released after the app was installed — reinstall the app on the
  store after releasing the scope change.
- **`diff`/`apply` reports "No product with this ID currently exists"**:
  the product was deleted, or merged/re-created (new GID) since export —
  re-export and re-apply your edits to the new row.
- **Everything shows as "stale"**: the CSV is old relative to live data —
  re-export and redo the edits, or review each stale product individually
  before using `--include-stale`.
- **A collection name in the CSV won't resolve**: either it's a typo (fix
  it — this tool will never auto-create a collection to cover a typo), the
  title matches more than one collection (rename one in Shopify Admin to
  disambiguate, since collections are matched by title only for CSV
  convenience — the underlying match is always the collection's GID), or
  it's a smart/automated collection (remove it from the CSV; its
  membership can't be edited here).
- **A metafield write fails with a validation userError**: check
  `supplement.npn` is exactly 8 digits, `compliance.regulatory_status` is
  one of the four allowed values, `compliance.regulatory_source` is a full
  `https://` URL, and `compliance.last_verified` is `YYYY-MM-DD`.

## Regulatory enrichment

```bash
python -m catalog_admin enrich regulatory
```

Fetches the live catalogue, checks known NPNs against Health Canada's LNHPD,
and writes a proposal CSV. The command is read-only with respect to Shopify;
the proposal still goes through the normal `diff` and `apply` workflow.

Matching is conservative: an exact NPN is the only path to
`Verified - Health Canada`. NPNs may come from an existing metafield, supplier
copy, or the human-verified registry in `enrichment/curated.py`; every one is
looked up against the live Health Canada record before being proposed. Products
without a confirmed NPN remain `Needs review`.

`llm_provider.py` remains an unimplemented interface for future merchandising
copy. It deliberately cannot write regulatory facts, certifications, or
allergen claims.

## Tests

```bash
python -m pytest
```

Covers CSV/collection parsing, tag and metafield diffing, blank-vs-`__CLEAR__`
semantics, duplicate/stale/malformed product ID detection, NPN/URL/date/
regulatory-status validation, protected-field detection, and a CLI-level
test that proves `apply` without `--commit` never sends a single mutation
to Shopify (every Shopify call is mocked; an unexpected mutation call would
fail the test by hitting an unmocked route).

## One-off scripts

The catalogue CLI uses the credentials in .env. Store-specific scripts also
read atlas.local.json in this directory, or the file named by ATLAS_SETTINGS.
Copy atlas.settings.example.json and fill in only the fields used by the
script. Supply the numeric part of each Shopify ID. Keep this file local.

- apply_collective_shipping.py previews a shipping plan. Map each supplier
  name to its location, profile and rate (a CAD amount as a string) in
  shipping_suppliers. The profile names must start with shipping_profile_prefix.
  Set shipping_expected_variants from a fresh audit before using --commit.
- verify_collective_checkout.py checks cart quotes. Set checkout_destination
  and map each scenario name to a list of numeric variant IDs in checkout_scenarios.
- fix_nova_electrolytes_options.py checks the product, options and values
  before translating. It writes only with --commit.
- verify_shopify.py takes an Atlas CSV and compares the descriptions with
  Shopify. It writes output/shopify-verified.csv.

For the embedded app page, replace the SHOPIFY_CLIENT_ID placeholder at
deployment with the app's public client ID. Keep credentials, snapshots and
store exports out of Git.

Supplier-specific review decisions stay in local settings. supplier_rule matches
a title prefix or vendor. In supplier_exceptions, map a vendor to product titles
and each title to "manufacturer" or "review" for the corresponding supplier-only
note. Restore these rules from your own records before running enrichment.
