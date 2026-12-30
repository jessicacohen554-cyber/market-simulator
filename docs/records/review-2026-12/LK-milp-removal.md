# LK — the MILP unit-commitment stage is removed (2026-12-30)

**Ruling D4 (owner):** *"Let's kill the MILP then if it's not useful"*. Deleted under rule 26. The LP model is
unchanged: no keeper key moved, and the solver input and solution are identical before and after on eight of nine ISOs.

## Why

Rejected on all six ISOs tested. PJM, NWPP and SOCO were never tested. Everywhere except MISO's last arm, prices or
class energy moved out of band; the usual cause was too little combined-cycle (CC) capacity committed at peak, with
imports or peakers filling in. It also cost 1.4–43× the time of the two LP passes (the owner's ceiling was 3×).

| ISO | Verdict | What got worse (last adjudicated arm) | What got better | Total ÷ (P0+P1) |
|---|---|---|---|---|
| CAISO | R | price (C3a) out of band 2022–25, +11.0 to +13.5 %; CC energy 2025 | CC starts 0.92–0.97× measured in 2022–25 (keeper 2.9–3.3×) | 1.4–7.3× |
| ERCOT | R | unserved load: 129.4 GWh in 2021, 1.1 GWh in 2022; 11 pass→fail flips | CC and PRB coal energy 2019–20, fail→pass | 8.3–19.4× (UC-3); 15.7× (UC-4, 2019) |
| MISO | R | keeper-floors arm: CC energy 2022, gas fit 2021, forced steam share 2019 | dropping the steam-gas floor: starts 3.2–6.4× → 0.64–1.08× measured | 3.0–5.2× (UC-2) |
| NEISO | R | price 1.65 pp further from zero in 2021; no gated flip | 2020 price 0.5 pp closer; 2020 PRB daily shape | 21–28× |
| NYISO | R | steam-gas energy 2021; CC-CHP share 2023; 2024 price bar breached | no gate; unit-level floor failures 9 → 5 | 16–43× |
| SPP | R | 14 flips; price worse by up to 44 pp (2023); unserved 0.8 / 2.7 / 3.6 GWh in 2022 / 23 / 25 | gas fit 2022; > $200 hours 2019, 2020, 2024 | 7.3–12.5× (UC-4) |

- **MISO's last arm was not adjudicated.** UC-4 solved 2019–20 only and held the keeper's price level with no flip on
  a kill cell; the other years were stopped by memory. Its verdict rests on UC-3 arm A and the load-pocket arm.
- **SPP's RUC pass was inert.** About half of SPP's unserved energy was a frozen EIA-930 snapshot; that repair is kept.
- **Limit of the evidence.** Offer bands were set on the LP's looser commitment and were not re-tuned.

Sources, under `docs/records/<iso>/ucmilp/`: `RESULT-ucmilp4-*` (all six), `RESULT-ucmilp5-spp-*`, `RESULT-ucmilp3-{miso,ercot}-*`,
`RESULT-ucmilp-miso-ab-*`, `RESULT-ucmiso-vlr-*`; program log: `docs/uc-milp-program-plan-2026-10.md` §11.

## What was removed

| | Files deleted | Lines removed |
|---|---|---|
| `src` / `scripts` / `tests` | 14 / 25 / 30 | 7,830 / 4,520 / 6,111 |
| Everything, before this record | 74 (49 more edited) | 19,487 (221 added) |

- **Code:** `model/uc/`, `pipeline/uc.py`, `data/{commitment_demand,vlr_pocket_groups,load_forecast_vintages}.py`, the
  hooks in `solve.py`, `runner.py`, `run_calibration*.py`, floor mechanism 28 (id retired) and its RUC diagnostic row.
- **19 `ScenarioConfig` fields:** `unit_commitment_milp`, 14 `uc_*`, `vlr_pocket_commitment`,
  `spp_selfcommit_sector1_st_gas`, and two that could not run without the stage or were built only for its test arm:
  `spp_spinning_reserve_share` (with the LP's `reserve_synchronized` argument) and `coal_sync_floor_release`.
- **8 constants, 4 clean datatypes** (`uc-params`, `vlr-pocket-groups`, `load-forecast-error`, `load-forecast-vintages`)
  with their curate, derive and schema files, the benches and probes, and `campd_crosswalk.camd_to_eia_plant`
  (no other caller).
- **Tests** whose subject is gone, and the **docs** text (CLAUDE.md, spec §1.6/§1.9, `docs/codebase/09`; rule-history §34).
- **Matrix:** six sub-field rows deleted; one `unit_commitment_milp` row stays as a DELETED tombstone (repo convention).

**Kept:** commitment bridges, posture family, reserve co-optimisation, SPP stale-data repair and benchmarks, all raw
data, all results and dated records. Epoch ids 2026-10-15a/-15b/-18a and the constants' frozen hashes stay
(append-only) and can no longer match a live config.

## Keeper comparison (before vs after)

| Check | Result |
|---|---|
| Cache key, 61 keeper-years, replay path | 61 of 61 equal |
| Key rebuilt from each recorded config; default key per ISO | 70 of 70; 9 of 9 equal |
| Resolved config, 61 keeper-years | equal except the 19 deleted fields, each at its default |
| Solve-surface `moved` and `epochs` | equal |
| Solve-surface `fingerprint` and row count | **changed on all 61** (5–8 fewer rows per ISO): the hash covers every live constant. It is a stamp, not part of the key |
| LP, first 48 h of 2024, P0 and P1 (columns, rows, costs, objective, primal, duals) | identical: CAISO, ERCOT, MISO, NEISO, NWPP, NYISO, SOCO, SPP |
| Same LP check, PJM | **not run**: `pjm-da-virtuals` parquets are not in the repository; its keys and configs match |

MISO's `cache_key()` raises on a frozenset field, before and after; its rows compare the head hash instead.
No `_CACHE_KEY_RETIRED_FIELDS` entry was added: the fields were already dropped from the key at default, and an
entry would have moved every key. An old MILP shard recipe replayed at HEAD fails loudly on the unknown field.

## Tests

- Fast tier, once, all code changes in: **11,647 passed, 62 skipped, 3 expected failures, 0 failed**.
- Ruff lint and format, compileall and every CI check script pass, against base `bdd6f34e`.
- `ci_refactor_guards.py` first failed: two dated ERCOT evidence scripts name the deleted composer. They stay as they
  ran; the path is now in the guard's allowlist with its reason, the repo's convention.

## Left for the owner

- **Merging:** the PR needs the `intentional-shrink` label, or the file-integrity guard fails on the deleted files.
- **Raw data with no reader now:** `data/raw/load-forecast-vintages/` (SPP load forecasts 2019–25),
  `data/raw/vlr-pocket-groups/`, `data/raw/_validation-source/ercot_sced_uc_bands.json`. Keep or delete.
- **Side branches** `claude/ucmilp*`, `claude/uc-*` hold the MILP solve bundles; a session cannot delete them. The
  `uc-spp-control-*` branches are not MILP evidence: they hold an SPP control solve still awaiting a ruling.
