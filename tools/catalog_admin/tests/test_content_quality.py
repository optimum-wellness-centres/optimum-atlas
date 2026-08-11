from __future__ import annotations

import dataclasses

from catalog_admin.content_quality import (
    analyze_product,
    formatting_junk,
    has_boilerplate,
    is_weak_description,
    looks_french,
    serving_consistency_notes,
)


def test_looks_french_detects_french_copy():
    text = (
        "Ce produit contient des ingrédients naturels et biologiques. "
        "Aide à la santé et au bien-être avec une utilisation quotidienne."
    )
    assert looks_french(text) is True


def test_looks_french_does_not_flag_english_copy():
    text = (
        "This supplement contains high-quality ingredients and helps support "
        "daily wellness with a convenient serving size."
    )
    assert looks_french(text) is False


def test_looks_french_handles_empty_text():
    assert looks_french("") is False


def test_is_weak_description_flags_short_text():
    assert is_weak_description("Great product.") is True
    assert is_weak_description("A" * 200) is False


def test_has_boilerplate_detects_placeholder_phrases():
    assert has_boilerplate("Lorem ipsum dolor sit amet") == "lorem ipsum"
    assert has_boilerplate("A perfectly normal description of a real product.") is None


def test_formatting_junk_detects_pasted_html_document():
    html = "<html><head><meta charset='utf-8'></head><body><p>Text</p></body></html>"
    junk = formatting_junk(html)
    assert any("full HTML document" in j for j in junk)


def test_formatting_junk_ignores_clean_html():
    assert formatting_junk("<p>Clean <strong>description</strong>.</p>") == []


def test_serving_consistency_flags_mismatched_counts():
    metafields = {
        "supplement.serving_size": "1 capsule",
        "supplement.recommended_dose": "Take 2 capsules daily with food.",
    }
    notes = serving_consistency_notes(metafields)
    assert notes and "1" in notes[0] and "2" in notes[0]


def test_serving_consistency_silent_when_matching():
    metafields = {
        "supplement.serving_size": "2 capsules",
        "supplement.recommended_dose": "Take 2 capsules daily with food.",
    }
    assert serving_consistency_notes(metafields) == []


def test_serving_consistency_silent_when_data_missing():
    assert serving_consistency_notes({}) == []
    assert serving_consistency_notes({"supplement.serving_size": "2 capsules"}) == []


def test_analyze_product_aggregates_flags(live_product):
    weak_product = dataclasses.replace(live_product, description_html="<p>Short.</p>")
    flags = analyze_product(weak_product)
    assert flags.weak_description is True
    assert flags.has_any is True


def test_analyze_product_no_flags_for_clean_product(live_product):
    healthy = dataclasses.replace(
        live_product,
        description_html=(
            "<p>An easy-to-take magnesium bisglycinate formula designed for "
            "convenient daily supplementation, supporting normal muscle function "
            "and everyday wellness.</p>"
        ),
    )
    flags = analyze_product(healthy)
    assert flags.has_any is False
