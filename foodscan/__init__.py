"""foodscan — EU/US food-additive comparison engine.

A small library that takes a US grocery product's ingredient list and flags
ingredients by how the European Union regulates them, framed for a US shopper.
The EU is used purely as a more-precautionary second opinion; the engine states
regulatory facts only and makes no health or safety claims.

Typical use::

    from foodscan import analyze, build_report

    result = analyze("Sugar, Titanium Dioxide, Red 40, TBHQ")
    print(build_report(result))

The public surface is intentionally small; everything else is an implementation
detail of the pipeline (normalise -> match -> aggregate -> report).
"""

from foodscan.database import AdditiveDatabase, load_database
from foodscan.dietary import (
    DietaryDatabase,
    DietaryFlag,
    DietaryItem,
    analyze_dietary,
    build_dietary_report,
    count_seed_oils,
    load_dietary_database,
    summarize_seed_oils,
)
from foodscan.engine import analyze
from foodscan.models import (
    Additive,
    Confidence,
    EUStatus,
    Flag,
    MatchType,
    ProductResult,
    USStatus,
    severity_for,
)
from foodscan.report import build_report, format_flag_line

__all__ = [
    "analyze",
    "build_report",
    "format_flag_line",
    "load_database",
    "analyze_dietary",
    "build_dietary_report",
    "count_seed_oils",
    "summarize_seed_oils",
    "load_dietary_database",
    "DietaryDatabase",
    "DietaryFlag",
    "DietaryItem",
    "AdditiveDatabase",
    "Additive",
    "Flag",
    "ProductResult",
    "EUStatus",
    "USStatus",
    "Confidence",
    "MatchType",
    "severity_for",
]

__version__ = "0.1.0"
