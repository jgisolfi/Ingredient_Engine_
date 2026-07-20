# NEXT_STEPS.md — ideas beyond v0.1 (not built yet)

v0.1 is deliberately just the **engine**: a library + CLI. These are good ideas
captured for later so they don't get lost — and so they don't creep into the
current scope.

## Data & accuracy
- **Expand the dataset** beyond the current ~34 to cover more of the additives
  on common US labels (more emulsifiers, phosphates, gums, nitrites, sweeteners).
- **Finish verification** of all `unverified` records (see `NEEDS_VERIFICATION.md`)
  and add primary EUR-Lex Annex citations for the dye records.
- **Track more states** for `state_restricted` (NY, IL, etc.), and add a
  structured `states` field instead of free-text in `us_status_detail`.
- **Automated freshness checks** — a script that flags records whose
  `last_verified` is older than N months, or watches the Federal Register / EU
  amendments for changes.

## Engine capabilities
- **Open Food Facts integration** — look up a product by barcode and pull its
  ingredient list automatically, instead of pasting.
- **OCR of label photos** — read the ingredient panel from a phone photo
  (e.g. Tesseract or a hosted OCR API), then feed it to `normalize`.
- **Better parsing** — handle nested sub-ingredients ("contains 2% or less of:
  …"), allergen statements, and multi-language labels.
- **Confidence-aware matching** — surface near-miss fuzzy matches as "did you
  mean?" suggestions rather than silently dropping them.

## Product surfaces
- **FastAPI wrapper** — expose `analyze()` as a JSON HTTP endpoint so a web or
  mobile front-end can consume it.
- **Mobile app / web UI** — the consumer-facing product (out of scope here).

## Adjacent scoring ideas (keep separate from regulatory facts)
- **NOVA processing score** — classify how ultra-processed a product is.
- **Seed-oil flags** — ✅ a first version now exists as the separate
  `foodscan/dietary.py` layer (`data/dietary_flags.json`). Future work: add palm
  oil (the biggest 3-MCPD/glycidyl-ester source), tighten parsing of
  "vegetable oil (corn, canola…)" blends, and verify the generic-vegetable-oil
  record.
- Any further diet-preference filters must, like the seed-oil layer, stay
  clearly separated from the regulatory-fact engine, which makes no health
  claims.

## Engineering polish
- Package `foodscan` properly (build + publish), add CI (GitHub Actions running
  `pytest`), type-checking (`mypy`), and linting (`ruff`).
- Add a `--json` output mode to the CLI for machine consumption.
