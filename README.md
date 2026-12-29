# Optimum Atlas

Atlas pairs AI with the Shopify API to give Optimum Mind & Movement Collective field-level control across a catalogue of more than 300 products. A single instruction can target one description or a batch of products across the store.

[Watch the 42-second Shopify update](walkthrough.mp4)

## What changed

I used Codex in the VS Code terminal to rewrite 24 Unytii descriptions. The French text came from local working copies I prepared for the walkthrough. The store stayed in English throughout.

I checked the drafts for wording that made us sound like the manufacturer. Review also caught three products where “softgel” had become “capsule” and one flavour description that needed correcting.

After review and approval, Atlas backed up the originals and published all 24 descriptions in 17 seconds. A fresh read confirmed that every description matched the approved CSV and all 24 titles stayed the same.

![Verification of the published Shopify descriptions in the VS Code terminal](preview.png)

## Compare the wording

The [CSV](examples/descriptions.csv) contains the first sentence of each product description before and after the live update. Both columns show the English text customers saw.

To run the comparison locally with Python 3.10 or newer, use the following commands from the project folder.

```sh
python3 compare.py
python3 -m unittest discover -s tests
```

The public copy includes the comparison and validation code. It uses local record numbers and has no store credentials or publishing access.
