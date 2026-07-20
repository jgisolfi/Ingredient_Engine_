"""Tests for matcher.py — tokens into dataset records.

Covers the three match paths (exact, e-number, fuzzy) plus the precedence and
threshold behaviour we rely on elsewhere.
"""

from __future__ import annotations

from foodscan.database import AdditiveDatabase
from foodscan.matcher import match_token
from foodscan.models import MatchType


def test_exact_alias_match(database: AdditiveDatabase):
    """A known alias matches exactly with full score."""
    flag = match_token("red 40", database.index)
    assert flag is not None
    assert flag.additive.id == "allura_red_ac"
    assert flag.match_type is MatchType.EXACT
    assert flag.match_score == 100.0


def test_canonical_name_match(database: AdditiveDatabase):
    """The canonical name matches too, not just aliases."""
    flag = match_token("titanium dioxide", database.index)
    assert flag is not None
    assert flag.additive.id == "titanium_dioxide"
    assert flag.match_type is MatchType.EXACT


def test_e_number_match(database: AdditiveDatabase):
    """An e-number token resolves via the e-number index."""
    flag = match_token("e129", database.index)
    assert flag is not None
    assert flag.additive.id == "allura_red_ac"
    assert flag.match_type is MatchType.E_NUMBER


def test_fuzzy_match_tolerates_typo(database: AdditiveDatabase):
    """A small misspelling still matches, but is flagged as fuzzy."""
    # "tartrazene" (an 'i' typo'd to 'e') should still find tartrazine.
    flag = match_token("tartrazene", database.index)
    assert flag is not None
    assert flag.additive.id == "tartrazine"
    assert flag.match_type is MatchType.FUZZY
    assert flag.match_score < 100.0


def test_unrelated_token_does_not_match(database: AdditiveDatabase):
    """A plain food with no additive record returns None (becomes 'unmatched')."""
    assert match_token("sugar", database.index) is None


def test_weak_match_rejected_below_threshold(database: AdditiveDatabase):
    """Raising the threshold rejects a borderline fuzzy match rather than forcing it."""
    # With an absurdly high threshold, even a near-miss is rejected.
    assert match_token("tartrazene", database.index, fuzzy_threshold=99.5) is None


def test_empty_token_returns_none(database: AdditiveDatabase):
    assert match_token("", database.index) is None
    assert match_token("   ", database.index) is None
