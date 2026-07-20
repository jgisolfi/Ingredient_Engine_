"""Dietary-preference flags — a layer kept *separate* from the regulatory engine.

Some ingredients people care about — seed oils being the obvious example — do
**not** have an EU/US regulatory gap: corn, soybean, canola, sunflower, peanut
oil and friends are permitted foods in both the EU and the US. The popular "seed
oils are unhealthy" narrative is a contested *diet opinion*, not a regulatory
fact, and the core engine is forbidden from making health or safety claims.

So this module exists *outside* the `analyze`/`report` regulatory pipeline. It:

* states only neutral, factual, EU-benchmarked notes (e.g. "the EU sets binding
  limits on refining by-products that the US does not"),
* never assigns a regulatory severity or implies anything is unsafe,
* reuses the same banned-phrase guard as the regulatory report, so no health
  claim can leak in here either.

Keeping it as its own module + its own dataset (`data/dietary_flags.json`) is the
whole point: dietary opinion never contaminates the regulatory facts.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz, process

from foodscan.normalize import normalize
from foodscan.report import _assert_no_banned_phrases  # reuse the no-health-claims guard

DEFAULT_DIETARY_PATH = Path(__file__).resolve().parents[1] / "data" / "dietary_flags.json"

# Same conservative fuzzy bar as the regulatory matcher.
DEFAULT_FUZZY_THRESHOLD: float = 88.0


@dataclass(frozen=True)
class DietaryItem:
    """One dietary-flag record (mirror of a ``dietary_flags.json`` entry).

    Note there is deliberately **no severity** and no regulatory status here —
    this is descriptive, not a verdict.
    """

    id: str
    canonical_name: str
    aliases: tuple[str, ...]
    category: str            # e.g. "refined seed oil", "legume oil"
    is_seed_oil: bool
    composition_note: str    # neutral description of what the oil is
    eu_us_note: str          # factual EU-vs-US regulatory asymmetry, if any
    allergen_note: str       # factual allergen-labeling note, if any
    source_url: str
    last_verified: str
    confidence: str          # "verified" or "unverified"


@dataclass(frozen=True)
class DietaryFlag:
    """A matched dietary item plus how it was matched (mirrors models.Flag)."""

    item: DietaryItem
    matched_token: str
    is_fuzzy: bool
    match_score: float


@dataclass(frozen=True)
class DietaryDatabase:
    """Loaded dietary items plus simple lookup tables for matching."""

    items: tuple[DietaryItem, ...]
    by_exact: dict[str, DietaryItem]
    fuzzy_choices: dict[str, DietaryItem]

    def __len__(self) -> int:
        return len(self.items)


def load_dietary_database(path: Path | str | None = None) -> DietaryDatabase:
    """Load and index ``data/dietary_flags.json``.

    Args:
        path: Optional path; defaults to the bundled dataset.

    Returns:
        A :class:`DietaryDatabase` ready for matching.
    """

    data_path = Path(path) if path is not None else DEFAULT_DIETARY_PATH
    if not data_path.exists():
        raise FileNotFoundError(f"Dietary dataset not found at {data_path}")

    with data_path.open(encoding="utf-8") as handle:
        raw_records = json.load(handle)

    items: list[DietaryItem] = []
    by_exact: dict[str, DietaryItem] = {}
    fuzzy_choices: dict[str, DietaryItem] = {}

    for raw in raw_records:
        item = DietaryItem(
            id=raw["id"],
            canonical_name=raw["canonical_name"],
            aliases=tuple(raw.get("aliases", [])),
            category=raw.get("category", ""),
            is_seed_oil=bool(raw.get("is_seed_oil", False)),
            composition_note=raw.get("composition_note", ""),
            eu_us_note=raw.get("eu_us_note", ""),
            allergen_note=raw.get("allergen_note", ""),
            source_url=raw.get("source_url", ""),
            last_verified=raw.get("last_verified", ""),
            confidence=raw.get("confidence", "unverified"),
        )
        items.append(item)
        for name in (item.canonical_name, *item.aliases):
            key = name.lower().strip()
            if key:
                by_exact[key] = item
                fuzzy_choices[key] = item

    return DietaryDatabase(items=tuple(items), by_exact=by_exact, fuzzy_choices=fuzzy_choices)


def _match_token(token: str, db: DietaryDatabase, fuzzy_threshold: float) -> DietaryFlag | None:
    """Match one normalised token to a dietary item (exact, then fuzzy)."""

    token = token.strip()
    if not token:
        return None

    if token in db.by_exact:
        return DietaryFlag(item=db.by_exact[token], matched_token=token, is_fuzzy=False, match_score=100.0)

    if db.fuzzy_choices:
        best = process.extractOne(
            token,
            db.fuzzy_choices.keys(),
            scorer=fuzz.token_sort_ratio,
            score_cutoff=fuzzy_threshold,
        )
        if best is not None:
            choice, score, _ = best
            return DietaryFlag(item=db.fuzzy_choices[choice], matched_token=token, is_fuzzy=True, match_score=float(score))

    return None


def analyze_dietary(
    ingredients: str,
    database: DietaryDatabase | None = None,
    fuzzy_threshold: float = DEFAULT_FUZZY_THRESHOLD,
) -> tuple[DietaryFlag, ...]:
    """Find dietary-flag items (e.g. seed oils) in a raw ingredient string.

    This is intentionally a *parallel* analyzer to :func:`foodscan.engine.analyze`,
    not part of it. It shares only the normaliser.

    Args:
        ingredients: A raw ingredient string.
        database: Optional pre-loaded dietary database.
        fuzzy_threshold: Minimum similarity for fuzzy matches.

    Returns:
        A tuple of :class:`DietaryFlag`, each item reported once, in the order
        first seen.
    """

    if database is None:
        database = load_dietary_database()

    flags: list[DietaryFlag] = []
    seen_ids: set[str] = set()
    for token in normalize(ingredients):
        flag = _match_token(token, database, fuzzy_threshold)
        if flag is None or flag.item.id in seen_ids:
            continue
        seen_ids.add(flag.item.id)
        flags.append(flag)
    return tuple(flags)


def count_seed_oils(flags: tuple[DietaryFlag, ...]) -> int:
    """Count how many matched items are seed oils (peanut/palm/coconut excluded)."""

    return sum(1 for flag in flags if flag.item.is_seed_oil)


def summarize_seed_oils(flags: tuple[DietaryFlag, ...]) -> str:
    """One-line, glanceable summary of the seed oils in a product.

    Purely factual — a count and the names, no health framing. Useful as a
    header or footer line.

    Example:
        ``"Seed oils: 2 found (Corn oil, Canola oil (rapeseed oil))."``
    """

    names = [flag.item.canonical_name for flag in flags if flag.item.is_seed_oil]
    if not names:
        return "Seed oils: none found in this list."
    return f"Seed oils: {len(names)} found ({', '.join(names)})."


def build_dietary_report(flags: tuple[DietaryFlag, ...]) -> str:
    """Render dietary flags as neutral, EU-benchmarked notes (no health claims).

    The output is explicitly labelled as separate from the regulatory facts, so a
    reader never mistakes "contains a seed oil" for "the EU restricts this".

    Returns:
        A multi-line string. Empty-flags case returns a single honest line.
        Guaranteed free of banned health/safety phrases.
    """

    if not flags:
        report = "Dietary notes: no seed oils or tracked oils found in this list."
        _assert_no_banned_phrases(report)
        return report

    seed_oil_count = sum(1 for f in flags if f.item.is_seed_oil)
    lines: list[str] = [
        "Dietary notes (informational — NOT regulatory flags, and not a health or safety claim):",
        "",
    ]
    for flag in flags:
        item = flag.item
        label = "seed oil" if item.is_seed_oil else item.category
        lines.append(f"  • {item.canonical_name} ({label})")
        if item.composition_note:
            lines.append(f"      {item.composition_note}")
        if item.eu_us_note:
            lines.append(f"      EU vs US: {item.eu_us_note}")
        if item.allergen_note:
            lines.append(f"      Allergen: {item.allergen_note}")
        if flag.is_fuzzy:
            lines.append(f"      [approximate name match, {flag.match_score:.0f}% similar]")
        if item.confidence != "verified":
            lines.append("      (status unverified — confirm before relying on it)")

    lines.append("")
    lines.append(
        f"Found {seed_oil_count} seed oil(s) and {len(flags) - seed_oil_count} other tracked oil(s). "
        "Seed oils are permitted foods in both the EU and the US; the notes above describe "
        "factual labeling/processing differences only."
    )

    report = "\n".join(lines)
    _assert_no_banned_phrases(report)
    return report
