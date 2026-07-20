"""End-to-end tests for engine.py on realistic sample products.

These exercise the whole pipeline (normalise -> match -> aggregate) and lock in
the behaviours the report layer depends on: severity-descending order, correct
flag counts, and unmatched-token reporting.
"""

from __future__ import annotations

from foodscan.database import AdditiveDatabase
from foodscan.engine import analyze
from foodscan.models import EUStatus


def test_soda_like_product(database: AdditiveDatabase):
    """A soda with several flagged additives counts and orders them correctly."""
    raw = "Carbonated Water, Sugar, Caramel Color, Brominated Vegetable Oil, Yellow 6, Red 40"
    result = analyze(raw, database=database)

    flagged_ids = [f.additive.id for f in result.flags if f.additive.is_flagged]
    assert "brominated_vegetable_oil" in flagged_ids
    assert "allura_red_ac" in flagged_ids
    assert "sunset_yellow_fcf" in flagged_ids

    # Severity-descending order: BVO (3) must come before the warning dyes (2).
    severities = [f.severity for f in result.flags]
    assert severities == sorted(severities, reverse=True)

    # Plain ingredients with no record show up as coverage gaps, not flags.
    assert "carbonated water" in result.unmatched_tokens


def test_bread_with_flour_agents(database: AdditiveDatabase):
    """Flour treatment agents flag; an authorized emulsifier does not."""
    raw = "Enriched Flour, Water, Potassium Bromate, Azodicarbonamide, Soy Lecithin (E322)"
    result = analyze(raw, database=database)

    flagged_ids = [f.additive.id for f in result.flags if f.additive.is_flagged]
    assert "potassium_bromate" in flagged_ids
    assert "azodicarbonamide" in flagged_ids

    # Soy lecithin is authorized in the EU (severity 0): matched, but NOT flagged.
    matched_ids = [f.additive.id for f in result.flags]
    assert "soy_lecithin" in matched_ids
    assert result.eu_tier_counts[EUStatus.AUTHORIZED] >= 1


def test_clean_product_has_no_flags(database: AdditiveDatabase):
    """A product whose additives are all EU-authorized produces zero flags."""
    raw = "Water, Salt, Sugar, Potassium Sorbate"
    result = analyze(raw, database=database)
    assert result.flagged_count == 0


def test_severity_score_is_sum_of_flag_severities(database: AdditiveDatabase):
    """The top-line score equals the summed severities of the flags."""
    result = analyze("Titanium Dioxide, Red 40", database=database)
    # titanium dioxide (not_authorized = 3) + allura red (warning_required = 2)
    assert result.severity_score == 5


def test_same_additive_named_twice_counted_once(database: AdditiveDatabase):
    """Referencing one additive by name AND e-number flags it a single time."""
    result = analyze("Red 40, E129", database=database)
    ids = [f.additive.id for f in result.flags]
    assert ids.count("allura_red_ac") == 1


def test_empty_input_yields_empty_result(database: AdditiveDatabase):
    result = analyze("", database=database)
    assert result.flags == ()
    assert result.unmatched_tokens == ()
    assert result.severity_score == 0
