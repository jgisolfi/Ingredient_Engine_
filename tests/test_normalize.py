"""Tests for normalize.py — messy label strings into clean tokens.

These tests pin down the *contract* of the normaliser: what goes in, what comes
out. They double as documentation of the cleaning rules.
"""

from __future__ import annotations

import pytest

from foodscan.normalize import canonical_e_number, extract_e_numbers, normalize


def test_basic_split_and_lowercase():
    """Commas separate ingredients; output is lowercased and trimmed."""
    assert normalize("Sugar, Palm Oil, Cocoa") == ["sugar", "palm oil", "cocoa"]


def test_parenthetical_e_number_is_promoted():
    """'Soy Lecithin (E322)' yields both the name and the canonical e-number."""
    tokens = normalize("Soy Lecithin (E322)")
    assert "soy lecithin" in tokens
    assert "e322" in tokens


def test_percentages_are_stripped():
    """A '2%' qualifier should not survive into the token."""
    assert normalize("Cocoa 2%") == ["cocoa"]


def test_qualifiers_are_removed():
    """Marketing words like 'organic'/'natural' are dropped, keeping the core."""
    assert normalize("Organic Cane Sugar") == ["cane sugar"]
    assert normalize("Natural Vanilla Flavor") == ["vanilla flavor"]


def test_full_messy_label():
    """The end-to-end example from the brief normalises as expected."""
    raw = "Sugar, Palm Oil, Cocoa, Soy Lecithin (E322), Red 40, TBHQ"
    tokens = normalize(raw)
    assert tokens == ["sugar", "palm oil", "cocoa", "soy lecithin", "e322", "red 40", "tbhq"]


def test_parenthetical_inner_commas_do_not_break_the_group():
    """A '(Corn, Canola)' group splits inside the brackets, not across them."""
    tokens = normalize("Spices (Salt, Pepper)")
    assert "salt" in tokens
    assert "pepper" in tokens
    # The old bug produced a mangled "spices salt" token; that must not happen.
    assert "spices salt" not in tokens


def test_vegetable_oil_blend_distributes_the_word_oil():
    """'Vegetable Oil (Corn, Canola, and/or Sunflower Oil)' → each named oil."""
    tokens = normalize("Vegetable Oil (Corn, Canola, and/or Sunflower Oil), Salt")
    assert "vegetable oil" in tokens
    assert "corn oil" in tokens
    assert "canola oil" in tokens
    assert "sunflower oil" in tokens
    assert "salt" in tokens
    # The leftover 'or' from 'and/or' must not survive as its own token.
    assert "or" not in tokens
    assert "or sunflower oil" not in tokens


def test_non_oil_head_does_not_distribute():
    """Only an '... oil' head distributes; '(Salt, Pepper)' stays bare."""
    tokens = normalize("Seasoning (Salt, Pepper)")
    assert "salt" in tokens
    assert "salt oil" not in tokens


def test_semicolons_and_and_word_split():
    """Semicolons and the word 'and' also separate ingredients."""
    assert normalize("Salt; Water and Yeast") == ["salt", "water", "yeast"]


def test_duplicates_removed_order_preserved():
    """Repeated tokens collapse to one, first occurrence wins position."""
    assert normalize("Salt, Water, Salt") == ["salt", "water"]


def test_empty_and_whitespace_input():
    """Empty or whitespace-only input yields an empty list, never an error."""
    assert normalize("") == []
    assert normalize("   \n  ") == []


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("E129", ["e129"]),
        ("E 129", ["e129"]),
        ("e-129", ["e129"]),
        ("E160a", ["e160a"]),
        ("contains E322 and E471", ["e322", "e471"]),
        ("no e numbers here", []),
    ],
)
def test_extract_e_numbers(raw: str, expected: list[str]):
    """E-numbers are found regardless of spacing/case and canonicalised."""
    assert extract_e_numbers(raw) == expected


def test_canonical_e_number_form():
    assert canonical_e_number("129") == "e129"
    assert canonical_e_number("160A") == "e160a"
