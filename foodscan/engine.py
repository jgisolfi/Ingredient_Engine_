"""Top-level orchestration: ingredient string in, structured result out.

This module wires the pipeline together — normalise -> match -> aggregate — and
exposes the one function most callers need: :func:`analyze`. Everything it does
is built from the smaller, independently testable modules, so this file stays
short and readable.
"""

from __future__ import annotations

from foodscan.database import AdditiveDatabase, load_database
from foodscan.matcher import DEFAULT_FUZZY_THRESHOLD, match_token
from foodscan.models import EUStatus, Flag, ProductResult
from foodscan.normalize import normalize


def _count_by_tier(flags: list[Flag]) -> dict[EUStatus, int]:
    """Tally how many flags fall into each EU status tier.

    Every tier is present in the result (even with a count of 0) so downstream
    code can rely on the keys existing.
    """

    counts: dict[EUStatus, int] = {status: 0 for status in EUStatus}
    for flag in flags:
        counts[flag.additive.eu_status] += 1
    return counts


def analyze(
    ingredients: str,
    database: AdditiveDatabase | None = None,
    fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
) -> ProductResult:
    """Analyse a raw ingredient list and return a structured result.

    Args:
        ingredients: A raw ingredient string, exactly as a shopper might paste
            it from a label.
        database: A pre-loaded :class:`AdditiveDatabase`. If ``None``, the
            default dataset is loaded on demand. Pass one explicitly in tests or
            when analysing many products, to avoid re-reading the file.
        fuzzy_threshold: Minimum similarity for fuzzy matches (forwarded to the
            matcher).

    Returns:
        A :class:`ProductResult` containing the matched flags, any unmatched
        tokens (coverage gaps), per-tier counts, and a top-line severity score.
    """

    if database is None:
        database = load_database()

    tokens = normalize(ingredients)

    flags: list[Flag] = []
    unmatched: list[str] = []
    # One additive may be referenced twice (e.g. by name *and* E-number); track
    # ids we've already flagged so we report each additive once.
    flagged_ids: set[str] = set()

    for token in tokens:
        flag = match_token(token, database.index, fuzzy_threshold=fuzzy_threshold)
        if flag is None:
            unmatched.append(token)
            continue
        if flag.additive.id in flagged_ids:
            continue  # Already captured this additive via another token.
        flagged_ids.add(flag.additive.id)
        flags.append(flag)

    # Sort the most significant EU/US gaps first (severity desc), then by name
    # for a stable, readable order. The report layer relies on this ordering.
    flags.sort(key=lambda f: (-f.severity, f.additive.canonical_name.lower()))

    severity_score = sum(f.severity for f in flags)

    return ProductResult(
        flags=tuple(flags),
        unmatched_tokens=tuple(unmatched),
        eu_tier_counts=_count_by_tier(flags),
        severity_score=severity_score,
    )
