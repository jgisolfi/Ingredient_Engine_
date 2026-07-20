"""Turn a raw ingredient string into clean, matchable tokens.

Real labels are messy:

    "Sugar, Palm Oil, Cocoa, Soy Lecithin (E322), Red 40, TBHQ"

The matcher needs a tidy list to work with. This module is deliberately the
*only* place that knows about the gritty string-cleaning rules, so the matcher
and engine can stay simple.

The pipeline for one ingredient string:

1. Split on the separators labels actually use (commas, semicolons, " and ").
2. For each piece, pull any parenthetical content out as its own candidate
   token — ``"Soy Lecithin (E322)"`` becomes two tokens, ``"soy lecithin"`` and
   ``"e322"`` — because the bracketed part is often the E-number we most want.
3. Lowercase, strip percentages ("2%"), drop marketing qualifiers ("organic",
   "natural"), and squash whitespace.
4. Separately, scan for E-numbers anywhere in the text so the matcher can use
   them as high-confidence keys.

We lean on the standard-library ``re`` module throughout — no third-party
dependency is needed for this stage.
"""

from __future__ import annotations

import re

# Qualifier words that add no regulatory meaning. We remove them so that
# "organic cane sugar" and "sugar" normalise toward the same thing. This is a
# deliberately conservative list — over-stripping could merge distinct
# ingredients, so we only remove words that are purely descriptive.
_QUALIFIERS: frozenset[str] = frozenset(
    {
        "organic",
        "natural",
        "naturally",
        "artificial",
        "pure",
        "fresh",
        "raw",
        "concentrated",
        "concentrate",
        "dried",
        "powdered",
        "powder",
        "ground",
        "whole",
        "refined",
        "unrefined",
        "enriched",
        "fortified",
        "reduced",
        "low-fat",
        "nonfat",
        "fat-free",
        "color",
        "colour",
        "added",
        "for",
        "freshness",
        "or",  # left over from "and/or" once "and" has been split on
    }
)

# Separators between ingredients. We treat commas, semicolons, and the words
# "and"/"&" (with surrounding spaces) as boundaries. Newlines too, for pasted
# multi-line labels.
_SPLIT_PATTERN = re.compile(r"[,;\n]|(?:\band\b)|&", flags=re.IGNORECASE)

# An E-number: the letter E, optional space, 3–4 digits, optional lowercase
# letter suffix (e.g. "E160a"). Used both to extract numbers and to normalise
# their formatting to a canonical "e123" form.
_E_NUMBER_PATTERN = re.compile(r"\bE[\s-]?(\d{3,4}[a-z]?)\b", flags=re.IGNORECASE)

# A trailing or embedded percentage like "2%" or "0.5 %".
_PERCENT_PATTERN = re.compile(r"\d+(?:\.\d+)?\s*%")

# Anything that is not a letter, digit, or space. Stripped late so we don't
# accidentally destroy structure (like parentheses) we rely on earlier.
_PUNCT_PATTERN = re.compile(r"[^\w\s]")

# Collapse runs of whitespace to a single space.
_WHITESPACE_PATTERN = re.compile(r"\s+")

# A single parenthetical group, e.g. "(E322)" or "(Corn, Canola)".
_PAREN_PATTERN = re.compile(r"\(([^)]*)\)")

# Sentinel characters used to *temporarily* hide separators that live INSIDE a
# parenthetical, so the top-level split doesn't tear a "(Corn, Canola)" group
# apart at its inner commas. These code points never occur in real label text.
_PROTECT = {",": "\x00", ";": "\x01", "&": "\x03"}  # "and" handled separately (\x02)


def canonical_e_number(raw: str) -> str:
    """Normalise an E-number to lowercase, no-space form.

    Examples:
        ``"E 129"`` -> ``"e129"``; ``"E160A"`` -> ``"e160a"``.

    Args:
        raw: The digits-and-optional-suffix captured from an E-number, e.g.
            ``"129"`` or ``"160a"``.

    Returns:
        The canonical key, e.g. ``"e129"``.
    """

    return "e" + raw.lower()


def extract_e_numbers(text: str) -> list[str]:
    """Find every E-number in a string, returned in canonical ``e###`` form.

    Args:
        text: Any raw ingredient text.

    Returns:
        A list of canonical E-number keys, in order of appearance, e.g.
        ``["e322", "e129"]``. Empty if none are present.
    """

    return [canonical_e_number(m.group(1)) for m in _E_NUMBER_PATTERN.finditer(text)]


def _clean_token(piece: str) -> str:
    """Lowercase a single piece and strip percentages, punctuation, qualifiers.

    This is an internal helper (leading underscore = "not part of the public
    API"). It does the per-token scrubbing after the string has already been
    split and parentheticals pulled out.
    """

    piece = piece.lower()
    piece = _PERCENT_PATTERN.sub(" ", piece)
    piece = _PUNCT_PATTERN.sub(" ", piece)

    # Drop qualifier words, but only if doing so leaves something behind. We
    # never want to reduce a token to the empty string just because it happened
    # to be made entirely of qualifiers (rare, but "natural color" would
    # otherwise vanish — better to keep "color" than nothing... actually we let
    # it vanish here and the caller filters empties out, which is correct: a
    # token of only qualifiers carries no ingredient).
    words = [w for w in piece.split() if w not in _QUALIFIERS]
    cleaned = " ".join(words)

    return _WHITESPACE_PATTERN.sub(" ", cleaned).strip()


def _protect_parens(text: str) -> str:
    """Hide separators that live inside parentheses behind sentinel characters.

    So ``"Vegetable Oil (Corn, Canola, and/or Sunflower Oil)"`` keeps its
    ``(Corn, Canola, …)`` group intact through the top-level split, instead of
    being shredded at the inner commas. The sentinels are reversed by
    :func:`_restore` once we're safely inside the group.
    """

    def _repl(match: re.Match[str]) -> str:
        inner = match.group(0)
        for sep, sentinel in _PROTECT.items():
            inner = inner.replace(sep, sentinel)
        return re.sub(r"\band\b", "\x02", inner, flags=re.IGNORECASE)

    return _PAREN_PATTERN.sub(_repl, text)


def _restore(text: str) -> str:
    """Reverse :func:`_protect_parens` — turn sentinels back into separators."""

    for sep, sentinel in _PROTECT.items():
        text = text.replace(sentinel, sep)
    return text.replace("\x02", "and")


def _split_with_parentheticals(text: str) -> list[str]:
    """Split raw text into ordered pieces, promoting parenthetical content.

    Three behaviours matter here:

    * ``"soy lecithin (E322)"`` yields ``["soy lecithin", "E322"]`` — the
      bracketed part becomes its own candidate token.
    * Separators inside a parenthetical no longer break it apart (we protect
      them first), so ``"Oils (Corn, Canola)"`` splits *inside* the brackets
      into ``"Corn"`` and ``"Canola"`` rather than mangling the group.
    * **Oil-blend distribution:** when the text just before the brackets ends in
      "oil"/"oils", bare names inside inherit it — ``"Vegetable Oil (Corn,
      Canola, and/or Sunflower Oil)"`` becomes ``corn oil``, ``canola oil``,
      ``sunflower oil`` (so they actually match oil records) plus the head
      ``vegetable oil``. Original left-to-right order is preserved throughout.
    """

    protected = _protect_parens(text)
    pieces: list[str] = []

    for chunk in _SPLIT_PATTERN.split(protected):
        if not chunk or not chunk.strip():
            continue

        match = _PAREN_PATTERN.search(chunk)
        if match is None:
            pieces.append(_restore(chunk))
            continue

        head = _restore(chunk[: match.start()]).strip()
        tail = _restore(chunk[match.end() :]).strip()
        inside = _restore(match.group(1))

        if head:
            pieces.append(head)

        # If the head is an "... oil" phrase, distribute that category word onto
        # the bare names inside the brackets.
        distribute_oil = head.lower().endswith(("oil", "oils"))
        for part in _SPLIT_PATTERN.split(inside):
            part = part.strip()
            if not part:
                continue
            if distribute_oil and "oil" not in part.lower():
                part = f"{part} oil"
            pieces.append(part)

        if tail:
            pieces.append(tail)

    return pieces


def normalize(text: str) -> list[str]:
    """Normalise a raw ingredient string into a de-duplicated token list.

    This is the public entry point for this module.

    Args:
        text: A raw ingredient list as printed on a label, e.g.
            ``"Sugar, Palm Oil, Soy Lecithin (E322), Red 40, TBHQ"``.

    Returns:
        Clean, lowercase tokens with empties and duplicates removed, order
        preserved. E-numbers appear in canonical ``e###`` form. For the example
        above: ``["sugar", "palm oil", "soy lecithin", "e322", "red 40",
        "tbhq"]``.
    """

    if not text or not text.strip():
        return []

    tokens: list[str] = []
    seen: set[str] = set()  # Track what we've emitted to drop duplicates.

    for piece in _split_with_parentheticals(text):
        # A piece may itself be (or contain) an E-number; capture those first in
        # canonical form so "(E322)" reliably becomes the token "e322".
        for e in extract_e_numbers(piece):
            if e not in seen:
                seen.add(e)
                tokens.append(e)

        cleaned = _clean_token(piece)
        if not cleaned:
            continue
        # Note: if the piece was only "(E322)", ``cleaned`` is "e322", which the
        # E-number pass above already added to ``seen`` — so the check below
        # transparently drops it. No special case needed.
        if cleaned not in seen:
            seen.add(cleaned)
            tokens.append(cleaned)

    return tokens
