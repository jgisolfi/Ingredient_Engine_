# foodscan — EU/US food-additive comparison engine (v0.1)

[![tests](https://github.com/jgisolfi/Ingredient_Engine_/actions/workflows/tests.yml/badge.svg)](https://github.com/jgisolfi/Ingredient_Engine_/actions/workflows/tests.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)

A small, well-tested Python library (plus a CLI demo) that takes a US grocery
product's ingredient list and flags ingredients by **how the European Union
regulates them**, framed for an American shopper.

The product's whole reason to exist is to surface the **regulatory gap** between
the EU and the US: *"this ingredient is not authorized / is restricted / carries
a mandatory warning label in the EU, but is permitted here."* The EU is used
purely as a more-precautionary second opinion. The audience is American.

> **This tool states regulatory facts only.** It never makes a health or safety
> claim — it does not say anything is unsafe, toxic, or harmful, and it never
> implies the EU restriction makes anyone healthier. You draw your own
> conclusions.

---

## Quick start

```powershell
# 1. Create and activate a virtual environment (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run the interactive demo
python cli.py
```

On macOS/Linux the only difference is activation: `source .venv/bin/activate`.

### Using the CLI

```text
# Interactive: paste a list, see the flags, repeat (type 'quit' to exit)
python cli.py

# One-shot: pass the list as an argument
python cli.py "Sugar, Titanium Dioxide, Red 40, TBHQ"

# One-shot: pipe via stdin
echo "Red 40, Yellow 5, BVO" | python cli.py
```

Example output:

```text
Contains 3 ingredients the EU treats differently than the US:

  • Brominated vegetable oil — not authorized as a food additive in the EU.
    Banned in the US. FDA revoked the food-additive authorization for BVO ...
  • Titanium dioxide — not authorized as a food additive in the EU.
    Permitted in the US. ...
  • Allura Red AC — permitted in the EU, but products must carry a mandatory
    warning label. Permitted in the US ...
```

### Using the library

```python
from foodscan import analyze, build_report, load_database

db = load_database()                     # load + index the dataset once
result = analyze("Red 40, BVO", db)      # ProductResult dataclass
print(build_report(result))              # consumer-facing copy
```

### Running the tests

```powershell
pip install pytest
python -m pytest
```

---

## How it works — the pipeline

A raw ingredient string flows through four stages, each in its own module:

```
"Sugar, Soy Lecithin (E322), Red 40, TBHQ"
        │
        ▼  normalize.py      clean + split into tokens, pull out E-numbers
["sugar", "soy lecithin", "e322", "red 40", "tbhq"]
        │
        ▼  matcher.py        each token → an Additive (exact → e-number → fuzzy)
[Flag(red 40 …), Flag(tbhq …)]  +  unmatched: ["sugar"]
        │
        ▼  engine.py         aggregate: sort by severity, count tiers, score
ProductResult(...)
        │
        ▼  report.py         turn it into US-consumer copy (guardrails enforced)
"Contains 2 ingredients the EU treats differently than the US: …"
```

### Module map

| File | Responsibility |
|---|---|
| `foodscan/models.py` | Enums (`EUStatus`, `USStatus`, `Confidence`, `MatchType`) and dataclasses (`Additive`, `Flag`, `ProductResult`). The vocabulary everything else speaks. |
| `foodscan/normalize.py` | Raw label string → clean token list. The only place that knows the messy string-cleaning rules. |
| `foodscan/matcher.py` | Token → `Additive`, trying exact, then E-number, then fuzzy (rapidfuzz) matches, keeping the score. |
| `foodscan/database.py` | Load + validate `data/additives.json` into typed `Additive` objects and build the match index. |
| `foodscan/engine.py` | `analyze(ingredients) -> ProductResult`. Wires the pipeline together. |
| `foodscan/report.py` | `ProductResult` → consumer copy, with the language guardrails enforced in code. |
| `foodscan/dietary.py` | **Separate** dietary-preference layer (e.g. seed oils). Parallel to the regulatory pipeline, never part of it. Neutral, factual notes only — see below. |
| `data/additives.json` | The regulatory dataset — the **source of truth**. Human-editable; never hardcoded in logic. |
| `data/additives_schema.md` | Documents every field of a record. |
| `data/dietary_flags.json` | The dietary-layer dataset (seed oils etc.), kept separate from the regulatory data. |
| `cli.py` | The interactive / one-shot demo. |

A core design choice: **regulatory data lives in JSON, not in code.** The Python
reads the data; updating the law means editing `additives.json` and nothing
else. This is both good separation of concerns and what lets the dataset be
maintained without a programmer.

---

## The regulatory tier model (the heart of it)

EU status and US status are **two independent fields**, because an ingredient
can be, say, EU-`warning_required` and US-`permitted`.

**EU tiers** (and the `severity` 0–3 each implies, used to sort the biggest gaps
first):

| EU status | Meaning | Severity |
|---|---|---|
| `not_authorized` | Not on the EU permitted list / prohibited. | 3 |
| `warning_required` | Permitted, but the product must carry a mandatory consumer warning. **Not banned.** | 2 |
| `restricted` | Permitted, but only in certain foods / up to maximum levels. | 1 |
| `under_review` | Being re-evaluated by EFSA. | 0 |
| `authorized` | Permitted, no special restriction (not flagged). | 0 |

**US tiers:** `permitted`, `banned` (with effective date), `state_restricted`
(with state names), `under_review`.

### The distinction the product lives or dies on

`not_authorized` ≠ `restricted` ≠ `warning_required`. The most common factual
error in this space is calling a **warning-labeled** dye "banned in Europe." Most
US food dyes — Red 40, Yellow 5, Yellow 6 — are **not banned in the EU**; they
are permitted but must carry the label *"may have an adverse effect on activity
and attention in children"* (the "Southampton Six"). The engine keeps these
tiers distinct everywhere, and `tests/test_report.py` asserts that a
warning-labeled dye is never described as banned.

### Trust model

Every record has a `confidence` of `verified` or `unverified`. **`verified` is
only allowed with a real source URL and a `last_verified` date** — the loader
downgrades anything that claims otherwise. Unverified records are shown to users
with a clear "(status unverified)" tag. See **`NEEDS_VERIFICATION.md`** for the
per-ingredient checklist of what still needs confirming and exactly which source
to check.

---

## The dietary-flags layer (seed oils) — deliberately separate

Some ingredients people ask about — **seed oils** (corn, soybean, canola,
sunflower, etc.) and peanut oil — have **no EU/US regulatory gap**: they are
permitted foods in both. The popular "seed oils are unhealthy" narrative is a
contested *diet opinion*, not a regulatory fact, and the core engine is
forbidden from making health claims.

So this lives in its own module (`foodscan/dietary.py`) and its own dataset
(`data/dietary_flags.json`), **outside** the `analyze` → `report` regulatory
pipeline. It states only neutral, EU-benchmarked facts and never assigns a
regulatory severity. The genuine, citable asymmetry it surfaces is about
**refining and labeling**, not the plant:

- **3-MCPD & glycidyl esters** (refining by-products): the EU sets binding
  maximum levels (Reg (EU) 2020/1322); the US uses voluntary guidance, no
  binding limits.
- **Erucic acid** (canola/rapeseed): EU caps at 20 g/kg (Reg (EU) 2019/1870);
  US limits low-erucic rapeseed oil to under 2% of fatty acids.
- **Allergens** (peanut oil): peanut is a major allergen in both; highly refined
  oil is exempt from labeling, unrefined oil can retain protein.

```python
from foodscan import (
    analyze_dietary, build_dietary_report, summarize_seed_oils, load_dietary_database,
)

dd = load_dietary_database()
flags = analyze_dietary("Vegetable Oil (Corn, Canola, and/or Sunflower Oil), Peanut Oil", dd)
print(summarize_seed_oils(flags))    # one-liner: "Seed oils: 3 found (Corn oil, …)."
print(build_dietary_report(flags))   # full notes — informational, NOT a regulatory flag
```

`summarize_seed_oils` / `count_seed_oils` give a glanceable count (peanut, palm,
and coconut oil are matched but correctly excluded from the *seed*-oil count).
The normaliser also distributes a trailing "oil" across blends, so
`"Vegetable Oil (Corn, Canola, and/or Sunflower Oil)"` resolves to **corn oil,
canola oil, and sunflower oil** individually rather than landing as unmatched
text — see `tests/test_normalize.py`.

The same banned-phrase guard from `report.py` runs over this layer's output too,
so no health claim can leak in here either (`tests/test_dietary.py` checks it).

## Python concepts used (a learning guide)

This project is written to be read. A tour of the non-obvious choices:

- **Enums with a `str` mixin** (`class EUStatus(str, Enum)`, `models.py`). Gives
  a closed, typo-proof set of values that *also* behave as their string form, so
  they serialise straight to/from JSON. You get the safety of an enum without
  constantly converting to strings.

- **Frozen dataclasses** (`@dataclass(frozen=True)`). `@dataclass` auto-writes
  `__init__`/`__repr__`/`__eq__` from the annotated fields; `frozen=True` makes
  instances immutable. Reference data that should never change after loading is a
  perfect fit — accidental mutation becomes an error.

- **Computed `@property`** (`Additive.severity`). Rather than storing severity
  and risking it drifting from the EU status, we *derive* it on access from a
  single lookup table. One source of truth.

- **Type hints everywhere** (`str | None`, `dict[EUStatus, int]`, `Flag | None`).
  They document intent and let tools catch mistakes before runtime. The modern
  `X | Y` union syntax (PEP 604) reads better than `Optional[X]`.

- **`from __future__ import annotations`.** Makes all annotations lazy
  (strings), so we can use modern typing syntax and forward references on older
  interpreters without import-order headaches.

- **Pre-built index over linear scan** (`matcher.MatchIndex`). We build
  dictionaries (`by_exact`, `by_e_number`) once so each token lookup is O(1)
  instead of scanning the whole dataset. A small example of trading a bit of
  setup for fast repeated queries — the kind of thinking that matters at scale.

- **Compiled regular expressions** (`re.compile(...)` at module top in
  `normalize.py`). Compiling once and reusing is both faster and clearer than
  re-specifying patterns inline.

- **Guardrails enforced in code, not just convention** (`report._assert_no_
  banned_phrases`). The promise "no health/safety claims" is checked
  programmatically on the assembled output, so a stray word in the data fails
  loudly instead of shipping.

- **`pytest` fixtures** (`tests/conftest.py`). The dataset is loaded once per
  session and injected into tests by name. `@pytest.mark.parametrize` runs one
  test body over many input/output pairs.

- **Warnings-as-errors in tests** (`pyproject.toml` `filterwarnings`). If a
  record ever claims `verified` without a source, or a stored severity drifts
  from its EU status, the test suite fails — the data's integrity is part of CI.

---

## Dependencies

Deliberately minimal — standard library first.

- **`rapidfuzz`** — fast, well-tested fuzzy string matching for the matcher.
  Hand-rolling edit-distance would be slower and more error-prone. It is the
  only *matching* dependency.
- **`pytest`** — the test runner.

Everything else (`json`, `re`, `dataclasses`, `enum`, `pathlib`) is standard
library.

---

## Scope

This is the **engine only** (v0.1): a library + CLI. No mobile app, UI,
accounts, barcode scanning, or OCR. Ideas for later live in `NEXT_STEPS.md`.

> ⚠️ **Data accuracy:** the verified records were researched against
> authoritative sources (EUR-Lex, EFSA, FDA, state law) and dated, but
> regulation moves. Treat unverified records as drafts, and confirm anything
> before relying on it — start with `NEEDS_VERIFICATION.md`.

---

## License

Released under the [MIT License](LICENSE). The regulatory data in `data/` is
compiled from public government sources (EUR-Lex, EFSA, FDA, US state law); each
record cites its source, and this project is not affiliated with any regulator.
