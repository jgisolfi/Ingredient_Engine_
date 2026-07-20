"""Tests for report.py — consumer-facing copy and its guardrails.

The language rules from the brief are a *feature*, so they get tests:
- no banned health/safety phrases ever reach output,
- the EU tiers stay distinct (warning-labeled is never described as banned),
- unverified records are honestly tagged.
"""

from __future__ import annotations

import pytest

from foodscan.database import AdditiveDatabase
from foodscan.engine import analyze
from foodscan.report import (
    BANNED_PHRASES,
    _assert_no_banned_phrases,
    build_report,
    format_flag_line,
)


def _flag_for(result, additive_id: str):
    """Helper: pull the flag for a given additive id out of a result."""
    for flag in result.flags:
        if flag.additive.id == additive_id:
            return flag
    raise AssertionError(f"{additive_id} not found in result flags")


def test_banned_phrase_guard_raises():
    """The guard rejects any text containing a banned health/safety word."""
    with pytest.raises(AssertionError):
        _assert_no_banned_phrases("This additive is toxic.")


def test_banned_phrase_guard_passes_clean_text():
    """Neutral regulatory text passes the guard unchanged."""
    _assert_no_banned_phrases("Not authorized as a food additive in the EU.")


def test_every_banned_phrase_is_caught():
    """Each configured banned phrase is actually detected."""
    for phrase in BANNED_PHRASES:
        with pytest.raises(AssertionError):
            _assert_no_banned_phrases(f"prefix {phrase} suffix")


def test_warning_dye_is_not_called_banned(database: AdditiveDatabase):
    """Red 40 must read as 'warning label', never as banned in the EU."""
    result = analyze("Red 40", database=database)
    line = format_flag_line(_flag_for(result, "allura_red_ac"))
    assert "warning label" in line.lower()
    assert "banned" not in line.lower()


def test_not_authorized_phrasing(database: AdditiveDatabase):
    """Titanium dioxide reads as 'not authorized', the not_authorized tier."""
    result = analyze("Titanium Dioxide", database=database)
    line = format_flag_line(_flag_for(result, "titanium_dioxide"))
    assert "not authorized" in line.lower()


def test_unverified_record_is_tagged(database: AdditiveDatabase):
    """An unverified draft record is openly marked as such in its line."""
    result = analyze("TBHQ", database=database)
    line = format_flag_line(_flag_for(result, "tbhq"))
    assert "unverified" in line.lower()


def test_full_report_is_free_of_banned_phrases(database: AdditiveDatabase):
    """A big multi-additive report builds and passes the banned-phrase guard."""
    raw = (
        "Titanium Dioxide, Red 40, Yellow 5, Yellow 6, Potassium Bromate, "
        "Brominated Vegetable Oil, Azodicarbonamide, BHA, BHT, TBHQ, Erythrosine, "
        "Propylparaben, Soy Lecithin (E322), Sugar"
    )
    result = analyze(raw, database=database)
    report = build_report(result)  # would raise if a banned phrase slipped in
    assert "Contains" in report
    assert "Titanium dioxide" in report


def test_report_with_no_flags(database: AdditiveDatabase):
    result = analyze("Water, Salt", database=database)
    report = build_report(result)
    assert "No flagged ingredients" in report
