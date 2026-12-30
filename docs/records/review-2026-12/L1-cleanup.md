# L1 — cleanup map (2026-12-30, HEAD `bdd6f34e`)

**Result.** The model you need is about 92k lines of code inside a 954k-line repo. In a scratch copy I deleted 940 probes, 23 other one-off scripts, 30 attestation generators, all of `docs/records` and most of `results/` outside the keepers, and stripped every comment from the eight most commented source files. The fast suite still passed 11,789 tests; all 33 failures and errors were explained (below), none by the comment strip. A 24-hour ERCOT solve gave identical output in all 15 parquet files. **Most of the clutter can go without touching the model.** The part that will still be hard to read afterwards is the backcast runner: one 7,493-line function with 320 arguments.

**Fix first (measured).** `scripts/run_calibration_full.py`, the README quickstart, **crashes at HEAD** on any fresh run: `solve_and_persist() got an unexpected keyword argument 'coal_sync_ensemble_level'`. The flag is registered at `src/market_sim/pipeline/flags.py:190` but missing from the signature at `run_calibration_full.py:4762`; it is the only one missing. `scripts/run_capacity_hindcast.py --help` also crashes (unescaped `%` at line 1753).

## Where the lines are (measured)

| Area | Lines | Note |
|---|---|---|
| `src/` | 210k | **92k code, 57k comments, 51k docstrings** |
| `config/scenarios.py` | 26.4k | 4.1k code, **21.5k comments**; 981 fields (the desk said 948) |
| `scripts/` top level | 99k | the two backcast runners are 25k of it |
| `scripts/data` | 148k | 207 derive, 103 fetch, 81 curate, 38 build, 26 other |
| `scripts/probes` | 201k | one-run session scripts |
| `tests/` | 232k | |
| `docs/` | 1,351 MB | **1,119 MB is parquet under `docs/records/*/ucmilp/`** (the killed MILP) |

## (a) What a backcast and a forecast need

Import closure of the entry points, by AST, function-level imports included (measured).

| Path | src modules | scripts files (lines) |
|---|---|---|
| Forecast CLI `market_sim.runner` | 219 of 243 | 3 (1.9k) |
| Backcast solve and score | 232 of 243 | 22 (43k) |
| All 18 standing entry points (solve, score, dashboard, forecast, hindcast, promote, clean data) | 232 of 243 | 51 (66k) |

- Clean-data scripts are launched by file name (`regenerate_clean.py:167`), so an import trace misses them. A solve needs only the 24 datatypes in `scripts/lib/clean_profiles.py::SOLVE_SOURCES`, not all 81 curate scripts.
- `src` imports from `scripts` in 47 modules, mostly `scripts/lib/clean_io.py`. That is backwards; move it into `src`.
- Files the live code or tests read from the record folders. **Move these to `tests/fixtures` or `data/` first:** `docs/records/forecast/ff-t1-gate-verdicts.json`, `forecast/ffr-7c/exit-decode-2026-08-06.json`, `neiso/neiso-rc-r/exit-decode-2026-08-31.json`, `caiso/r-caiso-32/dmm_soc_outage_digitized.json`, `forecast/d48/devintage-positions-d45r-2026-09-04.json`, `forecast/d54/clearing-predecl-2026-09-05.json` (its test **skips silently** if absent), and `results/phase0/ercot/ercot{135,136,138,161}*.json`.

## (b) Config fields

Compared the live defaults with all 70 committed `run_config*.json` of the nine keepers, their `meta.json`, 327 forecast and hindcast configs, the ISO default overrides and `configs/*.yaml` (measured).

| Group | Fields | Proposal |
|---|---|---|
| Non-default in at least one keeper | 421 | keep; 324 of these are set by exactly **one** ISO, 20 by all nine |
| Never changed, default is a live value | 223 | keep; many are plain constants and could move to `constants.py` later |
| Never changed, off, policy or forecast levers | 59 | **keep** (carbon price, EAC, CES, entry/exit); 50 were never armed in any committed run |
| Never changed, off, calibration-only | **227** | retire: **155 are off switches** (safe first); 72 are `None`/0 overrides whose parent may be armed, so replace the read with its fallback |
| MILP, ISO-default or YAML-only | 51 | other lane, or keep |

The 227 include whole families: ERCOT offer-surface variants (57 `ercot_*`), four commitment postures, RCPF overlays, unused `coal_*` pass-through parameters (32), PJM reserve variants (23 `pjm_*`), CAISO seam variants (28 `caiso_*`). They account for about 4,600 lines in `scenarios.py`, 2,200 directly gated lines elsewhere in `src` and about 860 mentions in the runners; 117 test files name one. Only 30 have an explicit rejected/inert/refused verdict in the mechanism matrix, 26 are open or untested there and 168 have no row of their own. **Unused is measured; not worth keeping is a judgement.**

**How to retire one.** Earlier deletions set the pattern: delete the field, add it to `_CACHE_KEY_RETIRED_FIELDS` (`scenarios.py:59`, 13 entries), which puts the old default back into the hash (`:25054`) so cache keys do not move, and add a row to `_RULE26_DELETED_UNCONDITIONAL` in `replay_keeper.py`. A field already in the 438-entry *optional* list needs **no** retired entry (note at `scenarios.py:13082`); adding one would move the key. Of the 227, 96 are on that list and 131 are not. If a retired field was missed in `replay_keeper.py`, keeper replay hard-errors, which has happened before (`replay_keeper.py:174`).

## (c) Dead and one-off code

- **Probes:** 940 of 950 (194.6k lines) are not imported by anything outside the folder. The 10 that are (6.1k lines: `ercot90/123/136/138/163`, `nyiso164/242/243/248`, `o7_attribution_harness`) should move to `scripts/lib/`.
- 133 comments and strings cite a deleted probe path, and CI's script-reference check fails on them. Exempt `scripts/probes/` in `ci_refactor_guards.py` with a note naming the archive tag; do not edit 65 files.
- `scripts/lib/probe_census.py` cannot find these: it counts a citation in a comment as a use, and today it also matches files inside `.claude/worktrees`.
- **`src` is nearly all reachable:** 10 modules (2.7k lines) are not imported by any entry point, chiefly `plant_financials.py`, `ownership*.py`, `rcpf.py`, `campd_crosswalk.py`. Function-level dead code is small (66 functions, 2.1k lines); the largest is `pipeline/year.py::run_year_solve` (370 lines), written as the shared solve body for forecast and backcast but **called by neither**, so that sequence exists twice.
- **`scripts/data`:** 47 scripts (about 14k lines) are named by no source, contract, living doc or test. The other derive scripts are the provenance of committed inputs: **keep**, sorted into per-ISO folders.

## (d) Docs

| Directory | Files / MB | Split |
|---|---|---|
| `docs/records/*/ucmilp` | 1,878 / 1,229 | drop the 1,186 parquet now; text goes with the rest of the records |
| rest of `docs/records` | ~5,000 / 97 | archive; keep this review, the forecast rubric inputs above and one result note per keeper |
| `docs/*.md` (~130) | 7.6 MB | keep ~30 living (below); archive ~100 dated audits, prompts, handoffs |
| `docs/calibration-log`, `calibration-log.md`, `mechanism-testing-matrix.md` | 9.3 MB | archive |
| `docs/sessions`, `handoffs`, `shards`, `audit*`, `archive`, `hindcast-reports` | 154 / 1.3 | archive (`hindcast-reports` is written by `score_capacity_hindcast.py`: keep the folder) |
| `docs/codebase`, `multi-iso`, `governance`, `codebase-site`, `learning-hub` | 167 / 9.5 | keep; matrix page and its 5.6 MB of data go with the matrix |

Keep: spec, RUNBOOK, user-manual, testing, the data-contract docs, parameter-citations, both rubrics, binning, offer curve, ORDC/RCPF, thermal cycling, COD ramp, deliverability, probabilistic emissions, forward fuel / nuclear / capacity-price / new-build / transmission methods, licensing. `src`, scripts, docs and dashboard cite 1,956 record files; rewrite those links to the archive tag's GitHub URL.

## (e) Files to split, and where

| File | Seam |
|---|---|
| `run_calibration.py::run_year` (7,493 lines, 320 args) and `run_calibration_full.py::solve_and_persist` (3,465 lines, 326 args) | **290 of the 320 arguments repeat a config field name**, each mentioned a median 14 times across three files, and `_recorded_config` (1,324 lines) rebuilds the config a second time by hand. Pass one `ScenarioConfig`, built once. Then split: build inputs / solve / persist / report / CLI. |
| `runner.py::run_scenario_iso` (3,977 lines) | one function per numbered capacity-evolution step |
| `config/scenarios.py` | comments first; then plain base classes per topic (fuel, fleet, policy, evolution, one per ISO). The key hashes a flat, name-sorted dict (`:25074`), so inheritance should leave it unchanged (inferred). Five tools parse the class by AST and need updating: `check_cache_key_registration`, `key_provenance`, `check_forecast_parity`, `mech_matrix`, `build_forecast_dof_ledger`. |
| `reserves/spec.py`, `interchange/spec.py` | one file per ISO design (`_ercot_multiproduct_design` is 744 lines) |
| `fleet/arrays.py` | outage overlays (1,647), min-gen floors (1,251), availability (877) into three modules |

## (f) Rules and CI that serve only the calibration factory (proposal, owner decides)

- **Keep, shortened:** 1–14, 17–19, 24–26, 31, and rule 27 cut to "verify large pushes".
- **Retire if calibration is frozen:** 15, 16, 20–23, 28–30, 32–37 (15 rules on shards, promotion, dashboards, rubric, matrix, touchpoints). Rules 20, 21 and 23 are also the guard against overfitting. If calibration ever restarts, they come back first.
- **CI keep:** lint, fast tests, compile and import walk, cache-key registration. **Retire:** `check_mechanism_matrix`, `check_rubric_freeze`, `check_forecast_parity`, payload parity. Replace `audit_keepers` with one test that the nine baselines are present and unmodified. Also the matrix reminder hook and the CAISO fetch workflow.
- These scripts and their helpers are about 11k lines (inferred safe, not trialled); the matrix data and doc add 7.6 MB.

## Cuts, in order (one PR each)

| PR | Item | Size | Evidence | Risk | Effort |
|---|---|---|---|---|---|
| 0 | **Owner creates the archive tag, before the MILP removal merges** | – | – | none | minutes |
| 1 | Fix the two CLI crashes; test that every registered flag is accepted | few lines | measured | none | S |
| 2 | Drop parquet in `docs/records/*/ucmilp` | 1,119 MB | trial | low | S |
| 3 | Probes, `scripts/diagnostics`; rescue 10; exempt citations | 196k lines | traced + trial | low | S |
| 4 | 16 one-off scripts, 30 generators, 8 test files | 11k lines | traced + trial | low | S |
| 5 | Move the fixtures in (a); archive docs; relink; relax the evidence-path check in `forecast_parity_registry.py` | ~6,900 files, ~105 MB | trial | low | M |
| 6 | `results/` screens (`ff-t1f*`, `ffr*`, `scn-*`, …), `phase0`, `shard-artifacts`, `patches` | ~2,500 files, 176 MB | trial | low; the forecast dashboard links to some | S |
| 7 | Governance scripts, matrix, hooks; CLAUDE.md to about 60 lines | 11k lines, 7.6 MB | inferred | medium | M |
| 8 | Comments: one meaning line and one citation per field or constant | ~30k lines | trial, AST-identical | low | M |
| 9 | Retire the 155 off switches, one ISO family per PR | ~5–7k lines | measured unused | medium | L |
| 10 | One config object through the backcast runner | ~10–15k lines (estimate) | inferred | **highest** | L |
| 11 | Retire the 72 fallback fields; split the files in (e); move `clean_io` to `src`; per-ISO `scripts/data` | layout | inferred | medium | L |

**Acceptance test for 9–11, no solve needed:** rebuild the config for each of the 61 keeper ISO-years and require it to equal the committed `run_config_<year>.json`. Then a 24-hour solve per ISO, byte-compared before and after. `file-integrity-guard.yml` fails any PR that deletes a 300-line script unless it carries the `intentional-shrink` label.

**Not proposed for deletion:** the nine keeper bundles (492 MB of their 645 MB is `unit_marginal`, which the scoring lanes read) and `data/raw` (7.1 GB; not assessed file by file; the largest piece is 730 MB of ERCOT SCED).

## Preserving history

One tag on today's `main` keeps everything at no storage cost. **You have to create it** (GitHub → Releases → new tag, e.g. `archive-2026-12`): agent sessions get a 403 on tags (`FINDING-history-rewrite-2026-08-16.md` §3) and the remote has zero tags. Do not rewrite history; the August rewrite lost data. Cuts shrink the working tree and new shallow clones, not the size stored on GitHub. The remote also has 490 branches, which only you can delete; do that after tagging.

## Target layout

```
src/market_sim/   config/ (by topic) · data/ (+ clean_io) · model/ · policy/ · results/ · pipeline/ (backcast + forecast)
scripts/          ~20 entry points: run, score, dashboard, clean data    scripts/data/<ISO>/   scripts/lib/
tests/   data/    results/baselines/<ISO>/   docs/ (~30 living + codebase/)   learning-hub/   frontend/
```

## How each claim was checked

- **Trial (measured):** PRs 2–6 and an all-comments strip of 8 files (60.5k → 22.6k lines, AST identical), together, in one scratch copy. Fast suite: 11,789 passed, 18 failed, 15 errors. Two failures also occur in an uncut copy (it had no git commit). The rest are tests of a deleted script, of the files in (a) and PR 5, or of one `results/run-config-debt` file (drop that test in PR 6). Of 14 entry points, 13 load; the other is the `%` bug.
- **24-hour ERCOT 2024 solve**, cut copy vs uncut, default recipe, with the crashing flag dropped in both: 15 of 15 parquet identical, recorded config identical, same default cache key.
- **Not run:** slow, integration and full-data tests; any forecast solve; any other ISO; any keeper recipe.
- **Inferred only:** PR 7, PRs 9–11, and every line count marked estimate.
