# `additives.json` — record schema

`additives.json` is the **source of truth** for every regulatory fact in the
engine. It is a single JSON array; each element is one additive record. The code
in `foodscan/` only ever *reads* this file — updating the law means editing JSON,
never touching Python.

> **Golden rule:** never fabricate a status. If you are not certain, set
> `confidence` to `"unverified"` and leave the detail/source/date fields empty.
> A blank, honest record beats a confident wrong one.

## Fields

| Field | Type | Required | Description |
|---|---|---|---|
| `id` | string | yes | Stable, unique, lowercase snake_case identifier (e.g. `"potassium_bromate"`). Used as the primary key; duplicates fail to load. |
| `canonical_name` | string | yes | The display name shown to users (e.g. `"Potassium bromate"`). |
| `aliases` | string[] | yes | Other names the ingredient appears under on US labels — common names, US color names (`"red 40"`), chemical synonyms. Lowercase. Used for matching. Do **not** include the E-number here; use `e_number`. |
| `e_number` | string \| null | yes | EU E-number in canonical `e###` form (`"e129"`, `"e160b"`), or `null` if none. Matched exactly against `e###` tokens parsed from labels. |
| `category` | string | yes | Functional class (e.g. `"color"`, `"preservative"`, `"flour treatment agent"`). Informational. |
| `eu_status` | enum | yes | One of `not_authorized`, `restricted`, `warning_required`, `under_review`, `authorized`. See **EU tiers** below. |
| `eu_status_detail` | string | yes | One-sentence plain explanation of the EU status. **Leave `""` if unverified.** |
| `eu_regulation_ref` | string | yes | The governing EU instrument (e.g. `"Commission Regulation (EU) 2022/63"`, `"Regulation (EC) No 1333/2008, Annex V"`). |
| `eu_source_url` | string | yes | URL to an authoritative EU source. **`""` if unverified.** |
| `us_status` | enum | yes | One of `permitted`, `banned`, `state_restricted`, `under_review`. See **US tiers** below. |
| `us_status_detail` | string | yes | Plain explanation, **including effective dates** for bans and **state names** for `state_restricted`. `""` if unverified. |
| `us_source_url` | string | yes | URL to an authoritative US source (FDA, Federal Register, state law). `""` if unverified. |
| `severity` | int (0–3) | optional | Derived from `eu_status`. Stored for human readers; the code **recomputes** it and warns on mismatch. See mapping below. |
| `last_verified` | string | yes | ISO date (`"YYYY-MM-DD"`) the record was last confirmed against sources. `""` if never verified. |
| `confidence` | enum | yes | `"verified"` or `"unverified"`. **`"verified"` is only valid with a source URL *and* a `last_verified` date** — the loader downgrades and warns otherwise. |
| `notes` | string | no | Free-form context (defaults to `""`). |

## EU status tiers (and the severity they imply)

These tiers are deliberately distinct. The single most common error in this
space is collapsing `warning_required` into `not_authorized` (i.e. calling a
warning-labeled dye "banned in Europe"). Keep them separate.

| `eu_status` | Meaning | `severity` |
|---|---|---|
| `not_authorized` | Not on the EU permitted list / prohibited (the casual "banned"). | 3 |
| `warning_required` | Permitted, but the product must carry a mandatory consumer warning (e.g. the Southampton Six dyes). **Not banned.** | 2 |
| `restricted` | Permitted, but only in certain foods and/or up to maximum levels. | 1 |
| `under_review` | Currently being re-evaluated by EFSA. | 0 |
| `authorized` | Permitted with no special restriction. Not flagged. | 0 |

## US status tiers

US status is a **first-class, independently tracked field** because US rules are
changing quickly. An ingredient can be EU-`warning_required` and US-`permitted`,
or EU-`not_authorized` and US-`banned`.

| `us_status` | Meaning |
|---|---|
| `permitted` | Allowed federally. |
| `banned` | Prohibited by the FDA (put the effective/compliance dates in `us_status_detail`). |
| `state_restricted` | Banned/restricted by one or more states but **not** federally (name the states in `us_status_detail`). |
| `under_review` | FDA action pending. |

## The `confidence` contract

`confidence: "verified"` is a promise that a human checked this record against
the cited sources on `last_verified`. The loader enforces the minimum bar
(source URL + date) and downgrades anything that claims `"verified"` without
them. Everything else stays `"unverified"` and is surfaced to users with a
"(status unverified)" tag — see `NEEDS_VERIFICATION.md` for what to confirm.
