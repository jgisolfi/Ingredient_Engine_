"""Match normalised tokens against the additive dataset.

Given a clean token like ``"red 40"`` or ``"e129"``, decide which
:class:`~foodscan.models.Additive` (if any) it refers to. We try matches in
descending order of trust:

1. **E-number** — if the token is an E-number and the dataset has that
   E-number, it's an unambiguous hit (score 100).
2. **Exact name/alias** — the token equals a canonical name or a known alias
   (score 100).
3. **Fuzzy** — approximate string similarity via :mod:`rapidfuzz`, but *only*
   accepted above a tunable threshold, and we keep the score so callers can
   treat low-confidence matches differently. We never silently force a weak
   match.

Why ``rapidfuzz``? Labels misspell and abbreviate ingredients constantly, and
exact matching alone would miss "tartrazine" for "tartrazine". ``rapidfuzz``
gives fast, well-tested fuzzy string scoring; reimplementing Levenshtein
ourselves would be slower and more error-prone. It is the one matching
dependency we take on, and it is justified here.
"""

from __future__ import annotations

from dataclasses import dataclass

from rapidfuzz import fuzz, process

from foodscan.models import Additive, Flag, MatchType

# Default similarity threshold (0–100). Below this, a fuzzy match is rejected as
# too weak. 88 is conservative: it tolerates a typo or two but won't confuse
# distinct ingredients. Tunable per call so tests and power users can adjust.
DEFAULT_FUZZY_THRESHOLD: float = 88.0


@dataclass(frozen=True)
class MatchIndex:
    """Pre-built lookup tables over the dataset for fast matching.

    Building these once (rather than scanning the whole dataset per token) keeps
    matching cheap even as the dataset grows. ``database.py`` constructs one of
    these and hands it to the matcher.

    Attributes:
        by_exact: Maps a lowercased name/alias to its additive. Used for O(1)
            exact hits.
        by_e_number: Maps a canonical ``e###`` key to its additive.
        fuzzy_choices: Maps every searchable name/alias string to its additive,
            used as the candidate pool for fuzzy scoring.
    """

    by_exact: dict[str, Additive]
    by_e_number: dict[str, Additive]
    fuzzy_choices: dict[str, Additive]


def build_index(additives: list[Additive]) -> MatchIndex:
    """Construct a :class:`MatchIndex` from a list of additives.

    Args:
        additives: The loaded dataset.

    Returns:
        A populated index. If two records share an alias (a data error), the
        later one wins; the loader is responsible for catching such clashes.
    """

    by_exact: dict[str, Additive] = {}
    by_e_number: dict[str, Additive] = {}
    fuzzy_choices: dict[str, Additive] = {}

    for additive in additives:
        # Every name and alias becomes an exact + fuzzy candidate. We lowercase
        # to match the normaliser's output.
        names = [additive.canonical_name, *additive.aliases]
        for name in names:
            key = name.lower().strip()
            if not key:
                continue
            by_exact[key] = additive
            fuzzy_choices[key] = additive

        if additive.e_number:
            by_e_number[additive.e_number.lower().strip()] = additive

    return MatchIndex(by_exact=by_exact, by_e_number=by_e_number, fuzzy_choices=fuzzy_choices)


def match_token(
    token: str,
    index: MatchIndex,
    fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
) -> Flag | None:
    """Match a single normalised token to an additive, or return ``None``.

    Args:
        token: A normalised token from :func:`foodscan.normalize.normalize`.
        index: The match index built by :func:`build_index`.
        fuzzy_threshold: Minimum similarity (0–100) to accept a fuzzy match.

    Returns:
        A :class:`Flag` describing the match and its quality, or ``None`` if the
        token could not be matched (caller should record it as unmatched).
    """

    token = token.strip()
    if not token:
        return None

    # 1. E-number — most reliable signal.
    if token in index.by_e_number:
        additive = index.by_e_number[token]
        return Flag(additive=additive, matched_token=token, match_type=MatchType.E_NUMBER, match_score=100.0)

    # 2. Exact name or alias.
    if token in index.by_exact:
        additive = index.by_exact[token]
        return Flag(additive=additive, matched_token=token, match_type=MatchType.EXACT, match_score=100.0)

    # 3. Fuzzy — only if we clear the threshold. ``process.extractOne`` returns
    # the best (choice, score, key) tuple; ``token_sort_ratio`` is order-
    # insensitive, so "sodium benzoate" and "benzoate sodium" still score high.
    if index.fuzzy_choices:
        best = process.extractOne(
            token,
            index.fuzzy_choices.keys(),
            scorer=fuzz.token_sort_ratio,
            score_cutoff=fuzzy_threshold,
        )
        if best is not None:
            choice, score, _ = best
            additive = index.fuzzy_choices[choice]
            return Flag(additive=additive, matched_token=token, match_type=MatchType.FUZZY, match_score=float(score))

    return None
