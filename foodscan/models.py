"""Core data types for the food-additive comparison engine.

This module defines *what the data looks like* — the enums and dataclasses that
every other module reads or produces. Keeping these definitions in one place
means the rest of the code can speak in precise types (an ``EUStatus`` rather
than a loose string), which lets Python catch whole categories of mistakes for
us and makes the code self-documenting.

Two Python concepts worth understanding here (explained more in the README):

* ``Enum`` — a fixed set of named values. We mix in ``str`` (``class
  EUStatus(str, Enum)``) so each member *is* a string. That means an
  ``EUStatus`` compares equal to its raw JSON value (``EUStatus.NOT_AUTHORIZED
  == "not_authorized"``) and serialises straight back to JSON, while still
  giving us a closed, typo-proof vocabulary.
* ``@dataclass`` — a decorator that auto-generates ``__init__``, ``__repr__``,
  ``__eq__``, etc. from the annotated fields. ``frozen=True`` makes instances
  immutable, which is exactly what we want for reference data that should never
  be mutated after loading.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class EUStatus(str, Enum):
    """How the European Union regulates an additive.

    The whole product hinges on keeping these tiers *distinct*. The most common
    factual error in this space is collapsing ``WARNING_REQUIRED`` into
    ``NOT_AUTHORIZED`` — i.e. calling a dye that merely needs a warning label
    "banned in Europe". The engine must preserve the difference everywhere.
    """

    NOT_AUTHORIZED = "not_authorized"   # Not on the EU permitted list / prohibited.
    RESTRICTED = "restricted"           # Permitted, but only under conditions (foods, max levels).
    WARNING_REQUIRED = "warning_required"  # Permitted, but the product must carry a consumer warning.
    UNDER_REVIEW = "under_review"       # Currently being re-evaluated by EFSA.
    AUTHORIZED = "authorized"           # Permitted with no special restriction. Not flagged.


class USStatus(str, Enum):
    """How the United States regulates an additive.

    A first-class field, *not* an assumption — US rules are changing quickly
    (Red 3, brominated vegetable oil, state-level bans), so an ingredient's US
    status has to be tracked and dated on its own.
    """

    PERMITTED = "permitted"                 # Allowed federally.
    BANNED = "banned"                       # Prohibited by the FDA (effective date goes in the detail).
    STATE_RESTRICTED = "state_restricted"   # Banned/restricted by one or more states, not federally.
    UNDER_REVIEW = "under_review"           # FDA action pending.


class Confidence(str, Enum):
    """How much we trust a record.

    ``VERIFIED`` is only allowed when a record carries a real source URL and a
    ``last_verified`` date. Anything else stays ``UNVERIFIED`` — a blank, honest
    record is fine; a confident wrong one is a credibility killer.
    """

    VERIFIED = "verified"
    UNVERIFIED = "unverified"


# Severity is *derived* from the EU status (the brief specifies this mapping),
# so we compute it in code rather than trusting whatever is stored in the JSON.
# Keeping it as a single lookup table means there is exactly one place to change
# the policy. The report layer uses severity to sort the biggest EU/US gaps
# first.
_EU_SEVERITY: dict[EUStatus, int] = {
    EUStatus.NOT_AUTHORIZED: 3,
    EUStatus.WARNING_REQUIRED: 2,
    EUStatus.RESTRICTED: 1,
    EUStatus.UNDER_REVIEW: 0,
    EUStatus.AUTHORIZED: 0,
}


def severity_for(eu_status: EUStatus) -> int:
    """Return the 0–3 severity score derived from an EU status.

    Args:
        eu_status: The EU regulatory tier.

    Returns:
        ``3`` for ``not_authorized`` down to ``0`` for ``under_review`` /
        ``authorized``.
    """

    return _EU_SEVERITY[eu_status]


class MatchType(str, Enum):
    """How a parsed token was linked to a dataset record.

    Surfacing this lets the report distinguish a rock-solid exact hit from a
    fuzzy guess, so we never silently present a weak match as fact.
    """

    EXACT = "exact"        # Token equalled a canonical name or alias outright.
    E_NUMBER = "e_number"  # Token resolved via its E-number (e.g. "e129").
    FUZZY = "fuzzy"        # Approximate match above the similarity threshold.


@dataclass(frozen=True)
class Additive:
    """One additive record — the in-memory mirror of an ``additives.json`` entry.

    This is *reference data*: immutable once loaded. Every regulatory fact lives
    in the JSON file, never hardcoded in logic, so the law can be updated
    without touching code.
    """

    id: str
    canonical_name: str
    aliases: tuple[str, ...]
    e_number: str | None
    category: str
    eu_status: EUStatus
    eu_status_detail: str
    eu_regulation_ref: str
    eu_source_url: str
    us_status: USStatus
    us_status_detail: str
    us_source_url: str
    last_verified: str  # ISO date string, or "" if never verified.
    confidence: Confidence
    notes: str = ""

    @property
    def severity(self) -> int:
        """Severity derived live from ``eu_status`` (see :func:`severity_for`).

        We expose this as a computed property so the value can never drift out
        of sync with the EU status, regardless of what the JSON happens to say.
        """

        return severity_for(self.eu_status)

    @property
    def is_flagged(self) -> bool:
        """True when the EU treats this additive differently enough to surface.

        ``authorized`` (and bare ``under_review``) carry severity 0 and are not
        flagged, so the app stays honest and does not alarm on everything.
        """

        return self.severity > 0


@dataclass(frozen=True)
class Flag:
    """A matched additive plus the metadata about *how* it was matched.

    The engine produces one ``Flag`` per recognised ingredient. It bundles the
    full :class:`Additive` record with the token that triggered it and the match
    quality, so the report layer has everything it needs in one object.
    """

    additive: Additive
    matched_token: str       # The normalised token that produced the match.
    match_type: MatchType
    match_score: float       # 0–100 similarity (100 for exact / e-number hits).

    @property
    def severity(self) -> int:
        """Convenience pass-through to the underlying additive's severity."""

        return self.additive.severity


@dataclass(frozen=True)
class ProductResult:
    """The full structured output of analysing one ingredient list.

    Attributes:
        flags: Matched additives, each with its match metadata.
        unmatched_tokens: Tokens we could not confidently match — surfaced so
            dataset coverage gaps are visible rather than hidden.
        eu_tier_counts: Count of flags per EU status tier (handy for summaries).
        severity_score: Sum of flag severities; a single top-line number for
            ranking whole products.
    """

    flags: tuple[Flag, ...]
    unmatched_tokens: tuple[str, ...]
    eu_tier_counts: dict[EUStatus, int] = field(default_factory=dict)
    severity_score: int = 0

    @property
    def flagged_count(self) -> int:
        """Number of ingredients the EU treats differently from the US."""

        return sum(1 for f in self.flags if f.additive.is_flagged)
