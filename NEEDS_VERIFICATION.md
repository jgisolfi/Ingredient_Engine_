# NEEDS_VERIFICATION.md

The trust model of this product depends on every flagged record having a real
source and a verification date. This file is your **work queue**: it tells you,
per ingredient and per field, exactly which authoritative source to check before
anything ships.

Nothing here should be taken as settled. Even the records currently marked
`verified` were confirmed on **2026-06-26** and must be re-checked periodically —
US rules in particular are moving fast.

---

## The authoritative sources (check against these, not blogs)

**European Union**
- **EU Union list of authorized additives** — Regulation (EC) No 1333/2008 (the
  framework) and its Annexes II–V as amended by Regulation (EU) No 1129/2011.
  The Annexes are the actual permitted-use lists.
  → Commission additives portal: <https://food.ec.europa.eu/food-safety/food-improvement-agents/additives_en>
  → Searchable additives database: <https://food.ec.europa.eu/food-safety/food-improvement-agents/additives/database_en>
- **Primary law text (EUR-Lex):** search the CELEX number, e.g. Reg (EU)
  2022/63 → <https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32022R0063>
- **EFSA re-evaluations** (for `under_review` / safety opinions):
  <https://www.efsa.europa.eu/en/topics/topic/food-additives>
- The mandatory dye warning lives in **Reg (EC) No 1333/2008, Annex V**.

**United States (federal)**
- **FDA Color Additive Status List:** <https://www.fda.gov/industry/color-additives/color-additive-status-list>
- **FDA Substances Added to Food (SCOGS / food additive status):**
  <https://www.fda.gov/food/food-additives-petitions/substances-added-food-formerly-eafus>
- **eCFR Title 21** (the binding regulation text): <https://www.ecfr.gov/current/title-21>
- **Federal Register** (for new bans/revocations and effective dates):
  <https://www.federalregister.gov>

**United States (states)**
- **California Food Safety Act (AB 418)** signing text:
  <https://www.gov.ca.gov/wp-content/uploads/2023/10/AB-418-Signing.pdf>
- Track other states (e.g. California's later "School Food Safety Act" AB 2316,
  and bills in NY, IL, etc.) — `state_restricted` records must list every state.

---

## Verified records — re-confirm on a schedule

These have sources and a `last_verified` date in the JSON. Re-check the ones
marked **(moving)** most often.

| Ingredient | EU side — confirm | US side — confirm |
|---|---|---|
| Titanium dioxide (E171) | Reg (EU) 2022/63 still in force (note: under legal challenge) | FDA still permits 21 CFR 73.575 **(moving)** |
| Brominated vegetable oil | Still absent from Union list | FDA revocation effective 2 Aug 2024 / compliance Aug 2025 — confirm enforced **(moving)** |
| Potassium bromate | Still not on Union list | CA AB 418 status; watch for **federal** FDA action **(moving)** |
| Azodicarbonamide | Still not authorized | FDA 45 ppm flour limit; FDA was reviewing — check status **(moving)** |
| Propylparaben (E216) | Confirm delisting (Dir 2006/52/EC) carried into current Annexes | CA AB 418; any federal move **(moving)** |
| Erythrosine / Red 3 (E127) | Annex II limited uses (cocktail/candied cherries) + max levels | FDA revocation 15 Jan 2025; food compliance 15 Jan 2027 **(moving)** |
| Allura Red AC / Red 40 (E129) | Annex V warning still required; still **permitted** (not banned) | FDA 21 CFR 74.340; watch FDA/state dye actions **(moving)** |
| Tartrazine / Yellow 5 (E102) | Annex V warning; still permitted | FDA 21 CFR 74.705 **(moving)** |
| Sunset Yellow / Yellow 6 (E110) | Annex V warning; still permitted | FDA 21 CFR 74.706 **(moving)** |
| BHA (E320) | Annex II food categories + max levels | FDA 21 CFR 172.110; FDA reviewing — check **(moving)** |
| BHT (E321) | Annex II food categories + max levels | FDA 21 CFR 172.115 |

> Note on dye colors: the EU `eu_source_url` for several records points to the
> FSAI labelling guidance / Commission portal rather than the primary Annex
> text. Upgrade these to the exact EUR-Lex Annex citation when you have it.

---

## Unverified records — confirm before relying on them

Every record below is a **draft** filled from general knowledge: status enums are
populated so the engine runs, but `confidence` is `unverified`, all detail/source
fields are empty, and the report tags them "(status unverified)". Confirm each
against the source named, then fill `*_status_detail`, `*_source_url`,
`last_verified`, and set `confidence: "verified"`.

| Ingredient (id) | Draft EU / US | EU source to check | US source to check |
|---|---|---|---|
| Fast Green FCF / Green 3 (`fast_green_fcf`, E143) | not_authorized / permitted | Union list — confirm E143 is absent | FDA Color Additive Status List (21 CFR 74.203) |
| Brilliant Blue FCF / Blue 1 (`brilliant_blue_fcf`, E133) | authorized / permitted | Annex II | FDA Color Additive Status List (74.101) |
| Indigotine / Blue 2 (`indigotine`, E132) | authorized / permitted | Annex II | FDA Color Additive Status List (74.102) |
| TBHQ (`tbhq`, E319) | restricted / permitted | Annex II uses + levels | 21 CFR 172.185 |
| Sodium benzoate (`sodium_benzoate`, E211) | restricted / permitted | Annex II uses + levels | 21 CFR 184.1733 |
| Potassium sorbate (`potassium_sorbate`, E202) | authorized / permitted | Annex II | 21 CFR 182.3640 |
| Sodium nitrite (`sodium_nitrite`, E250) | restricted / permitted | Annex II max levels (tightened 2023) | 21 CFR 172.175 |
| Carrageenan (`carrageenan`, E407) | restricted / permitted | Annex II (e.g. infant-formula limits) | 21 CFR 172.620 |
| MSG (`monosodium_glutamate`, E621) | restricted / permitted | Annex II max levels (2017 review) | 21 CFR 182.1 / GRAS |
| Caramel color IV (`caramel_color_iv`, E150d) | restricted / permitted | Annex II + EFSA 4-MEI opinion | 21 CFR 73.85; CA Prop 65 for 4-MEI |
| Partially hydrogenated oils (`partially_hydrogenated_oils`) | restricted / banned | Reg (EU) 2019/649 (2% industrial trans-fat cap) | FDA PHO GRAS removal (Fed. Reg. 2015; compliance 2018–2021) |
| Olestra (`olestra`) | not_authorized / permitted | Union list — confirm absent | 21 CFR 172.867 (label warning removed 2003) |
| Cochineal / Carmine (`cochineal_carmine`, E120) | authorized / permitted | Annex II + allergen labelling | 21 CFR 73.100; FDA carmine labelling rule |
| Annatto (`annatto`, E160b) | authorized / permitted | Annex II | 21 CFR 73.30 |
| Aspartame (`aspartame`, E951) | authorized / permitted | Annex II — **check if the EU phenylalanine warning maps to `warning_required`** | 21 CFR 172.804 |
| Acesulfame potassium (`acesulfame_potassium`, E950) | authorized / permitted | Annex II max levels | 21 CFR 172.800 |
| Sucralose (`sucralose`, E955) | authorized / permitted | Annex II | 21 CFR 172.831 |
| Polysorbate 80 (`polysorbate_80`, E433) | restricted / permitted | Annex II uses + levels | 21 CFR 172.840 |
| Propylene glycol (`propylene_glycol`, E1520) | restricted / permitted | Annex II (carrier/uses + levels) | 21 CFR 184.1666 |
| Calcium propionate (`calcium_propionate`, E282) | authorized / permitted | Annex II | 21 CFR 184.1221 |
| Dimethylpolysiloxane (`dimethylpolysiloxane`, E900) | restricted / permitted | Annex II uses + levels | 21 CFR 173.340 |
| Potassium iodate (`potassium_iodate`) | not_authorized / permitted | Union list — confirm not authorized as flour agent | 21 CFR 136 / FDA dough conditioners |
| Soy lecithin (`soy_lecithin`, E322) | authorized / permitted | Annex II | 21 CFR 184.1400 |

---

## How to mark a record verified

1. Open the source(s) above and confirm the current EU and US status.
2. In `data/additives.json`, fill `eu_status_detail`, `eu_source_url`,
   `us_status_detail`, `us_source_url`, and set `last_verified` to today
   (`YYYY-MM-DD`).
3. Set `confidence` to `"verified"`.
4. Run `python -m pytest`. The suite (with warnings-as-errors) will fail if a
   record claims `verified` without a source/date, or if a stored `severity`
   no longer matches its EU status. A green run means the record is internally
   consistent.
