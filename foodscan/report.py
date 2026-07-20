"""Turn a :class:`ProductResult` into US-consumer-facing report copy.

This is the layer that talks to the shopper, so it is where the brief's language
rules live and are *enforced in code*, not just by convention:

* **EU is the benchmark, US is home.** Every line frames the EU status as a
  second opinion and states the US status plainly.
* **Regulatory facts only — no health or safety claims.** A set of banned words
  (``toxic``, ``poison``, ``unsafe`` …) must never appear in output. We assert
  this at the end of report generation; if a banned word ever slips into a data
  field, the build fails loudly rather than shipping a claim we promised never
  to make.
* **Banned ≠ restricted ≠ warning-labeled.** Each EU tier gets its own phrasing,
  preserving the distinction the whole product depends on.
* **Honesty about confidence.** Unverified records are tagged as such; verified
  ones show their ``last_verified`` date.
"""

from __future__ import annotations

from foodscan.models import Confidence, EUStatus, Flag, ProductResult, USStatus

# Words/phrases that must never appear in consumer-facing output. The product
# states regulatory facts and lets the reader draw conclusions; it never makes a
# health or safety claim. This list is checked programmatically (see
# :func:`_assert_no_banned_phrases`).
BANNED_PHRASES: tuple[str, ...] = (
    "toxic",
    "poison",
    "chemical-free",
    "chemical free",
    "non-toxic",
    "nontoxic",
    "unsafe",
    "dangerous",
    "will harm you",
    "harmful",
)

# Human-readable phrasing for each EU tier, written to keep the tiers distinct.
# Note "warning_required" is explicitly NOT framed as banned.
_EU_PHRASING: dict[EUStatus, str] = {
    EUStatus.NOT_AUTHORIZED: "not authorized as a food additive in the EU",
    EUStatus.RESTRICTED: "restricted in the EU (permitted only under set conditions)",
    EUStatus.WARNING_REQUIRED: "permitted in the EU, but products must carry a mandatory warning label",
    EUStatus.UNDER_REVIEW: "currently under re-evaluation by the EU food-safety authority (EFSA)",
    EUStatus.AUTHORIZED: "authorized in the EU with no special restriction",
}

# Human-readable phrasing for each US tier.
_US_PHRASING: dict[USStatus, str] = {
    USStatus.PERMITTED: "permitted in the US",
    USStatus.BANNED: "banned in the US",
    USStatus.STATE_RESTRICTED: "permitted federally in the US, but restricted by one or more states",
    USStatus.UNDER_REVIEW: "under review by the US FDA",
}


def _assert_no_banned_phrases(text: str) -> None:
    """Fail loudly if any banned health/safety phrase appears in ``text``.

    This is a safety net, not a substitute for writing careful copy. It runs on
    the fully assembled report — including text that came from the dataset — so
    a stray "toxic" in a data field can never reach the user.

    Raises:
        AssertionError: If a banned phrase is present.
    """

    lowered = text.lower()
    for phrase in BANNED_PHRASES:
        if phrase in lowered:
            raise AssertionError(
                f"Report copy contains the banned phrase {phrase!r}. The engine "
                f"states regulatory facts only and must not make health/safety claims. "
                f"Check the dataset fields feeding this report."
            )


def _confidence_tag(flag: Flag) -> str:
    """Return a short trust tag to append to a flag's line."""

    if flag.additive.confidence is Confidence.UNVERIFIED:
        return "(status unverified — confirm before relying on it)"
    if flag.additive.last_verified:
        return f"(verified {flag.additive.last_verified})"
    return "(verified)"


def _fuzzy_note(flag: Flag) -> str:
    """Flag low-confidence (fuzzy) matches so weak guesses are never silent."""

    from foodscan.models import MatchType

    if flag.match_type is MatchType.FUZZY:
        return f" [approximate name match, {flag.match_score:.0f}% similar]"
    return ""


def format_flag_line(flag: Flag) -> str:
    """Format one matched additive as a single consumer-facing line.

    Example:
        ``"Titanium dioxide — not authorized as a food additive in the EU.
        Permitted in the US. (verified 2026-06-26)"``
    """

    additive = flag.additive
    eu = _EU_PHRASING[additive.eu_status]
    us = _US_PHRASING[additive.us_status]

    line = f"{additive.canonical_name} — {eu}. {us[0].upper()}{us[1:]}."

    # Append the specific US detail when present (e.g. effective dates, which
    # states), since the US side is the part that moves fastest.
    if additive.us_status_detail:
        line += f" {additive.us_status_detail}"

    line += _fuzzy_note(flag)
    line += f" {_confidence_tag(flag)}"
    return line


def build_report(result: ProductResult, *, show_unmatched: bool = True) -> str:
    """Build the full consumer-facing report string from a result.

    Args:
        result: The analysed product.
        show_unmatched: Whether to list tokens we could not match (useful for
            spotting dataset coverage gaps; you may hide it in a polished demo).

    Returns:
        A multi-line report, EU-as-benchmark, obeying all section-2 language
        rules. Guaranteed free of banned health/safety phrases.
    """

    lines: list[str] = []

    flagged = [f for f in result.flags if f.additive.is_flagged]

    if not flagged:
        lines.append("No flagged ingredients: nothing here is treated differently by the EU in our dataset.")
    else:
        noun = "ingredient" if result.flagged_count == 1 else "ingredients"
        lines.append(f"Contains {result.flagged_count} {noun} the EU treats differently than the US:")
        lines.append("")
        # Flags arrive already sorted by severity (see engine.analyze).
        for flag in flagged:
            lines.append(f"  • {format_flag_line(flag)}")

    if show_unmatched and result.unmatched_tokens:
        lines.append("")
        lines.append(
            f"Not in our dataset ({len(result.unmatched_tokens)}): "
            + ", ".join(result.unmatched_tokens)
        )
        lines.append("(These were not recognised — absence of a flag is not a statement about them.)")

    report = "\n".join(lines)

    # Final guardrail: the assembled copy must contain no banned phrases.
    _assert_no_banned_phrases(report)
    return report
