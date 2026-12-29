# Optimum Atlas

Atlas helps Optimum Mind & Movement review product edits in batches. A single spreadsheet can contain new product names, changes to collections and accidental edits to fields that should stay fixed. This public edition runs the comparison and validation code against a small, fictional catalogue.

[Watch the 13-second walkthrough](walkthrough.mp4)

![Optimum Atlas preview](preview.png)

## Try the example

Download the repository using **Code → Download ZIP**, extract it, and open **preview.html** in a browser. It works offline.

- **All products** shows five products from the sample spreadsheet.
- **Proposed edits** compares the current and proposed titles, search text, tags and collections for two products.
- **On hold** explains why a protected stock code and an outdated product record need attention.

The fifth product stays unchanged. No store account, installation or sign-in is needed to view the example.

## Change a row

Edit the title for `sample-05` in [examples/edits.csv](examples/edits.csv). Save the CSV, then run the following from the project folder with Python 3.10 or newer.

```sh
python3 preview.py
```

Reload **preview.html** to see the new title next to the old one. Blank cells keep their existing values. The comparison uses the same fictional reference catalogue on every run. Regenerating the page replaces the previous preview.

## How the review works

[preview.py](preview.py) reads the CSV and builds a report from the comparison engine. [models.py](catalog_admin/models.py) defines the editable and reference fields. [validators.py](catalog_admin/validators.py) checks duplicate products, protected fields, stale exports, collection membership, HTML structure and metadata formats. [diff.py](catalog_admin/diff.py) computes the differences. The report separates flagged rows from the proposed changes.

The public copy uses local sample IDs and a sample protected collection. It contains no live store connection, product import or publishing step. All comparison logic uses the Python standard library.

Run the test suite with `python3 -m unittest discover -s tests`.
