"""Command-line demo for the foodscan engine.

Two ways to run it:

* **Interactive (default):** ``python cli.py`` — paste an ingredient list at the
  prompt, see the flagged report, repeat. Type ``quit`` (or press Ctrl-C) to
  exit.
* **One-shot:** ``python cli.py "Sugar, Red 40, TBHQ"`` — analyse a single list
  and exit. You can also pipe via stdin: ``echo "Red 40" | python cli.py``.

This file is intentionally thin: all the real work lives in the ``foodscan``
package. The CLI only handles input/output.
"""

from __future__ import annotations

import sys

from foodscan import (
    analyze,
    analyze_dietary,
    build_dietary_report,
    build_report,
    count_seed_oils,
    load_database,
    load_dietary_database,
    summarize_seed_oils,
)
from foodscan.database import AdditiveDatabase
from foodscan.dietary import DietaryDatabase


def _ensure_utf8_stdout() -> None:
    """Make stdout UTF-8 so bullets/dashes render on a Windows console.

    Python 3.7+ exposes ``reconfigure`` on the standard streams. Wrapped in a
    try/except because some environments (e.g. redirected pipes) don't support
    it, and a pretty console is not worth crashing over.
    """

    try:
        sys.stdout.reconfigure(encoding="utf-8")  # type: ignore[union-attr]
    except (AttributeError, ValueError):
        pass


def analyze_and_print(
    text: str,
    database: AdditiveDatabase,
    dietary_database: DietaryDatabase | None = None,
) -> None:
    """Analyse one ingredient string and print its report(s).

    The regulatory report comes first. If a dietary database is supplied and any
    dietary items (e.g. seed oils) are present, a clearly-separated second
    section follows — it is informational only, never a regulatory flag.
    """

    result = analyze(text, database=database)

    # Run the separate dietary pass too (if available) so the footer can show a
    # glanceable seed-oil count alongside the regulatory headline numbers.
    dietary_flags = ()
    if dietary_database is not None:
        dietary_flags = analyze_dietary(text, database=dietary_database)

    print()
    print(build_report(result))
    print()
    # A compact footer with the headline numbers, useful at a glance.
    print(
        f"[summary] {result.flagged_count} flagged · "
        f"severity score {result.severity_score} · "
        f"{count_seed_oils(dietary_flags)} seed oil(s) · "
        f"{len(result.unmatched_tokens)} not in dataset"
    )

    if dietary_flags:
        print()
        print("-" * 70)
        print(summarize_seed_oils(dietary_flags))  # one-line view first
        print()
        print(build_dietary_report(dietary_flags))


def run_interactive(database: AdditiveDatabase, dietary_database: DietaryDatabase) -> None:
    """Run the paste-a-list-see-the-flags loop until the user quits."""

    print("foodscan — EU/US food-additive comparison (v0.1)")
    print("Paste a product's ingredient list and press Enter. Type 'quit' to exit.")
    print("The EU is used as a more-precautionary benchmark; this tool states")
    print("regulatory facts only and makes no health or safety claims.\n")

    while True:
        try:
            text = input("ingredients> ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nGoodbye.")
            return

        if not text:
            continue
        if text.lower() in {"quit", "exit", "q"}:
            print("Goodbye.")
            return

        analyze_and_print(text, database, dietary_database)
        print()  # Blank line before the next prompt.


def main(argv: list[str] | None = None) -> int:
    """Entry point. Returns a process exit code."""

    _ensure_utf8_stdout()
    argv = list(sys.argv[1:] if argv is None else argv)

    # Load the dataset once up front so we can report a friendly error if the
    # data file is missing or malformed, rather than a raw traceback.
    try:
        database = load_database()
        dietary_database = load_dietary_database()
    except (FileNotFoundError, ValueError) as exc:
        print(f"Could not load a dataset: {exc}", file=sys.stderr)
        return 1

    # One-shot mode: ingredients passed as arguments.
    if argv:
        analyze_and_print(" ".join(argv), database, dietary_database)
        return 0

    # One-shot mode: ingredients piped via stdin (non-interactive).
    if not sys.stdin.isatty():
        piped = sys.stdin.read().strip()
        if piped:
            analyze_and_print(piped, database, dietary_database)
            return 0

    # Otherwise, interactive loop.
    run_interactive(database, dietary_database)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
