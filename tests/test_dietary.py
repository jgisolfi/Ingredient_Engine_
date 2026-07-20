"""Tests for the dietary-flags layer (foodscan/dietary.py).

These confirm the layer stays *separate* and *neutral*: it detects seed oils
factually, keeps the EU/US notes honest, classifies peanut oil as a non-seed
legume oil, and — like the regulatory report — never emits a health claim.
"""

from __future__ import annotations

import pytest

from foodscan.dietary import (
    DietaryDatabase,
    analyze_dietary,
    build_dietary_report,
    count_seed_oils,
    load_dietary_database,
    summarize_seed_oils,
)
from foodscan.report import BANNED_PHRASES


@pytest.fixture(scope="session")
def dietary_db() -> DietaryDatabase:
    return load_dietary_database()


def test_corn_oil_detected_as_seed_oil(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Sugar, Corn Oil, Salt", database=dietary_db)
    ids = {f.item.id for f in flags}
    assert "corn_oil" in ids
    corn = next(f for f in flags if f.item.id == "corn_oil")
    assert corn.item.is_seed_oil is True


def test_peanut_oil_is_not_a_seed_oil_and_has_allergen_note(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Roasted Peanuts, Peanut Oil", database=dietary_db)
    peanut = next(f for f in flags if f.item.id == "peanut_oil")
    assert peanut.item.is_seed_oil is False
    assert "allergen" in peanut.item.allergen_note.lower()


def test_groundnut_oil_alias_matches_peanut_oil(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Groundnut Oil", database=dietary_db)
    assert any(f.item.id == "peanut_oil" for f in flags)


def test_canola_mentions_erucic_acid(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Canola Oil", database=dietary_db)
    canola = next(f for f in flags if f.item.id == "canola_oil")
    assert "erucic" in canola.item.eu_us_note.lower()


def test_palm_oil_detected_and_not_a_seed_oil(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Palm Oil, Sugar", database=dietary_db)
    palm = next(f for f in flags if f.item.id == "palm_oil")
    assert palm.item.is_seed_oil is False
    assert "3-mcpd" in palm.item.eu_us_note.lower()


def test_mustard_oil_is_a_reverse_gap(dietary_db: DietaryDatabase):
    """Mustard oil is the case where the US is the stricter regulator."""
    flags = analyze_dietary("Mustard Oil", database=dietary_db)
    mustard = next(f for f in flags if f.item.id == "mustard_oil")
    assert "reverse gap" in mustard.item.eu_us_note.lower()
    assert "us is stricter" in mustard.item.eu_us_note.lower()


def test_no_oils_means_no_flags(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Water, Sugar, Salt", database=dietary_db)
    assert flags == ()


def test_each_oil_reported_once(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Corn Oil, Corn Oil, Maize Oil", database=dietary_db)
    ids = [f.item.id for f in flags]
    assert ids.count("corn_oil") == 1


def test_report_is_free_of_health_claims(dietary_db: DietaryDatabase):
    flags = analyze_dietary(
        "Corn Oil, Soybean Oil, Canola Oil, Sunflower Oil, Peanut Oil", database=dietary_db
    )
    report = build_dietary_report(flags)  # would raise if a banned phrase appeared
    lowered = report.lower()
    for phrase in BANNED_PHRASES:
        assert phrase not in lowered
    # And it must clearly mark itself as not a regulatory flag.
    assert "not regulatory" in lowered or "not a regulatory" in lowered


def test_empty_report_is_honest(dietary_db: DietaryDatabase):
    report = build_dietary_report(())
    assert "no seed oils" in report.lower()


def test_seed_oil_count_excludes_non_seed_oils(dietary_db: DietaryDatabase):
    """Palm, coconut and peanut oil are matched but do NOT count as seed oils."""
    flags = analyze_dietary("Corn Oil, Sunflower Oil, Palm Oil, Peanut Oil", database=dietary_db)
    assert len(flags) == 4
    assert count_seed_oils(flags) == 2  # corn + sunflower only


def test_summarize_seed_oils_one_liner(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Corn Oil, Canola Oil, Palm Oil", database=dietary_db)
    line = summarize_seed_oils(flags)
    assert line.startswith("Seed oils: 2 found")
    assert "Corn oil" in line
    assert "Palm" not in line  # palm is not a seed oil


def test_summarize_seed_oils_none(dietary_db: DietaryDatabase):
    flags = analyze_dietary("Palm Oil, Coconut Oil", database=dietary_db)
    assert summarize_seed_oils(flags) == "Seed oils: none found in this list."


def test_vegetable_oil_blend_matches_each_named_oil(dietary_db: DietaryDatabase):
    """End-to-end: the parser fix lets a blend resolve to each oil record."""
    flags = analyze_dietary(
        "Vegetable Oil (Corn, Canola, and/or Sunflower Oil)", database=dietary_db
    )
    ids = {f.item.id for f in flags}
    assert {"corn_oil", "canola_oil", "sunflower_oil"} <= ids
