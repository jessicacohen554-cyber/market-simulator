# L4: LP health and bugs (2026-12-30)

## Answer

1. **The LP is healthy.** I ran four real one-week cases (three with a keeper's own recipe) and rebuilt each solution by hand. Every check closed. No LP bug found.
2. **The forecast inputs are not healthy.** Six confirmed defects sit in the forecast path. Two are large and apply to **every stored forecast**: solar output is cut by a
   leftover 2024 construction ramp, and MISO starts with a third of the solar it really has.
3. **The hindcast CO2 scores for PJM and ERCOT are wrong.** On the correct plants, PJM 2025 goes from FAIL (-29 %) to PASS (+8 %), and ERCOT 2025 from PASS (-2 %) to FAIL (+19 %).
4. **Backcast results are only lightly affected:** transmission losses are generated twice in PJM, CAISO and NYISO (0.3-1.3 % of energy), and 2024 inputs slip one day after February.

Labels: **M** measured (I ran it), **R** read (a repo record or code comment says so), **I** inferred. Scripts are in `docs/records/review-2026-12/data/L4/`.
Nothing was fixed. The MILP was skipped (D4). Outage overlays are not counted as a fault (D3).

## Task 1: LP health

### Hand check of real solves (M, `lp_hand_check.py`)

First 168 hours of the year, real fleet and data. The script intercepts each solve and recomputes the results from the inputs and the returned dispatch. P0 and P1 were both checked.

| Check | ERCOT 2023, default recipe | ERCOT 2024 keeper | NYISO 2024 keeper | CAISO 2025 keeper |
|---|---|---|---|---|
| Size (columns x rows) | 263,760 x 2,184 | 429,072 x 6,076 | 187,152 x 18,490 | 313,488 x 6,012 |
| Energy balance, worst zone-hour | 5e-12 MW | 2e-11 MW | 2e-11 MW, only after link losses (bug 5) | 4e-12 MW, only after link losses (bug 5) |
| Storage: state of charge, cyclic | 1e-12 MWh | 1e-12 | 5e-12 | 2e-12 |
| Storage: round trip vs its efficiency | 0.8500 = 0.8500 | same | 0.8126 = 0.8126 | 0.8500 = 0.8500 |
| Output above capacity x availability, or below floor | 0 | 0 | 0 | 0 |
| Objective rebuilt from dispatch | matches to $0.0001 | matches | matches | matches |
| Primal and dual objective gap | 5e-14 | 4e-16 | 0 | 5e-16 |
| Partly loaded units whose cost equals the zone price (P1) | 93 % | 93 % | 37 % | 43 % |
| The other partly loaded units | each has a binding hydro, reserve, ramp or budget row; cost equals price plus those duals to 1e-13 | same | same | same |

So price does equal marginal cost wherever nothing else binds, and the exceptions are all explained.

### Slow, integration and full-data tests (M)

The fast tier was not rerun. These tests need `data/clean`, which this checkout does not have. I built the needed parts in a scratch folder and reran the failures there.

| Part | First run | After building clean data |
|---|---|---|
| `tests/unit/model` | 36 passed, 1 skipped, 1 expected fail | not needed |
| `tests/regression` | 10 passed, 6 failed, 2 skipped | the 6 pass (includes multi-year 168 h forecast runs) |
| `tests/unit/pipeline`, `tests/unit/results` | 9 passed, 4 failed | the 4 pass |
| `tests/iso` | 3 passed, 8 skipped | all pass |
| `tests/scoring` | 10 passed, 4 failed | 3 of 4 pass; **1 real failure** |
| `tests/unit/data` | 40 passed, 3 failed | **1 real failure**; the 2 SPP tests pass |
| `tests/curation` (consume files) | 1 failed, 10 skipped, rest passed | the failure passes; the skips were not rebuilt |

- Real failure 1: `test_ff_readiness_battery.py:439` expects CAISO's calibration marker to be `complete`; it is now `withdrawn`. Stale test, no effect on results.
- Real failure 2: `test_caiso_eia930_clock_repair.py:306`. The committed CAISO battery-shape file cannot be rebuilt from today's data; it differs by up to 0.006 (about 1 %). Small.
- **Not run:** the 15-year golden forecast (`RUN_GOLDEN_FORECAST=1`; full-year solves, rule 32), and the 10 curation tests that need `lmp`, `load`, `generation`, `renewables`,
  `fleet` and ancillary-service clean tables.

### What is still unproven

No 8,760-hour solve was run. Not shown today: memory and time at full size, monthly hydro and fuel budgets across real months, February-March and summer hours, and that a keeper reproduces its stored result.
PJM, MISO, SPP, SOCO, NWPP and NEISO were not solved. To close this, in a solve container:

```
python3 scripts/regenerate_clean.py --solve-profile ERCOT
python3 scripts/replay_keeper.py results/calibration/closeout_ercot_l1_span --years 2024 --out-dir results/calibration/l4_replay_ercot_2024
```

Then compare `hourly/system_2024.parquet` and `class_hourly_2024.parquet` with the keeper's.

## Task 2: confirmed bugs, ranked by effect on results

| # | Defect | Where | How shown | Size | Fix | Stored results it changes |
|---|---|---|---|---|---|---|
| 1 | **Forecast solar and wind are cut by the 2024 construction ramp.** The month-by-month share of the fleet built during weather year 2024 multiplies output in every forecast year, for old and new capacity alike | `data/renewables.py:3247`, `:2918-2930`; default `scenarios.py:12569`; applied once at `runner.py:1589` | M, `forecast_vre_ramp.py`. Ramped totals equal the stored 2026 runs (MISO 94.4 / 9.2 TWh, ERCOT 126.5 / 75.1) | Solar: MISO **-32 %**, NYISO -22 %, ERCOT **-16 %** (January -29 %), NEISO -9 %, CAISO -7 %, PJM 0. ERCOT loses 16.7 TWh/yr, about 7 Mt CO2 (I, at 0.4 t/MWh), and more as solar grows | Turn the ramp off when `mode == "forecast"`, as is already done for hindcasts | All 65 campaign runs and all other plain forecasts except PJM's (little change) |
| 2 | **Forecast starting wind and solar are out of date.** Hand-rounded constants, marked "needs-citation" | `constants.py:5458-5535`, used at `renewables.py:3158` | M, `forecast_base_vre.py`, against end-2025 EIA-860 | MISO solar **7,000 vs 20,802 MW** (net -30 TWh/yr, roughly +15-20 Mt CO2, I). PJM solar 14,000 vs 18,049. ERCOT solar **38,000 vs 30,016** (+19 TWh). MISO also skips 10.3 GW of committed 2026-28 solar, because that switch is on only in ERCOT (`iso_configs.py:459`) | Read the EIA-860 total, as backcasts do; turn on committed additions everywhere | All MISO, ERCOT, PJM, NYISO and NEISO forecasts |
| 3 | **Hindcast CO2 is scored against the wrong plants.** ERCOT = all of Texas; PJM = 12 whole states; NEISO and SPP have no reference and go unscored without a warning | `scripts/score_capacity_hindcast.py:63-81`, `:1364-1389` | M, `co2_reference_basis.py`; agrees with eGRID 2023 (ERCOT 157.5, PJM 267.3 Mt) | See the table below | Add ERCOT, PJM, NEISO, SPP to the plant-level path (`:81`). Rescore only | CO2 lines of all `docs/hindcast-reports/` and `score.json` for those regions |
| 4 | **Forecast demand starts too high.** 2026+ growth rates are compounded from 2024, so 1-2 extra years of boom growth are added | `runner.py:452`; `constants.py:3767` | M, `forecast_demand_base.py`; known and left open (R, `FINDING-scn-load-2026-09-06.md` §5) | Model 2025 vs measured 2025: ERCOT **525 vs 488 TWh (+7.6 %)**, SOCO +9.7 %, CAISO +3.0 %, PJM +2.5 %, MISO +2.4 % | Start from measured 2025 load, or use the published yearly levels | All forecasts |
| 5 | **Transmission losses are generated twice.** EIA-930 demand already includes losses; the network then loses energy again | `model/loss_demand.py` (fix exists, off: `scenarios.py:19862`); `lp/rows.py:1711` | M, `keeper_energy_identity.py` | Extra generation 2023-25: PJM 2.5-4.0, CAISO 0.6-2.3, NYISO 1.7-1.9 TWh/yr (0.3-1.3 %). Mostly gas, so about +1 Mt each (I). ERCOT, MISO, NEISO, SPP: zero | Net losses out of demand using the scored pass's flows. A first version was tried and rejected in PJM (R); never tried in CAISO or NYISO | PJM, CAISO, NYISO keepers |
| 6 | **Carbon prices grow in nominal dollars; the model is in constant 2026 dollars.** Same fault for lignite and some Powder River Basin rail costs | `capacity_market.py:33-47`; `policy/cap_and_trade.py:146-205`; `data/fuel/coal.py:52,59`; convention at `constants.py:2210` | M: resolved prices; nothing deflates them, and `results/export.py:69` inflates again | Overstated 1.2x in 2035, **1.7x in 2050** (NYISO 2050: $120/t, about $70 in real terms; about $18/MWh on a gas plant) | Subtract inflation from the growth rates | CAISO, NYISO, NEISO forecasts; ERCOT coal |
| 7 | **PJM forecasts carry no RGGI price**, although the PJM keeper does | `policy/cap_and_trade.py:280-298` | M: resolves to $0 in 2030 and 2035 | Coal and gas in RGGI states run too cheaply. Not sized | Give the forecast branch the PJM series, with the membership states | All PJM forecasts |
| 8 | **2024 inputs slip one day after February 29.** The model clock drops that day; several loaders do not | `fleet/offer_surfaces.py:608,1221,1689,2094`; `reserves/spec.py:741`; `pipeline/ttc.py:315`; `neighbor_price.py:678`; `offer_curves.py:1855` | M, `leap_shift.py` | 7,344 hours use the wrong date. Gas price error averages $0.08/MMBtu, worst $0.77. NYISO on-peak reserve flag is wrong in 1,408 hours | Drop Feb 29, as `hubs.py:686` does | 2024 (and 2020) legs of ERCOT, PJM and NYISO keepers |
| 9 | **PJM drops new wind and solar plants it cannot place in a zone**, unless a switch is on. The keeper has it on; forecasts do not | `renewables.py:1357-1364`, `:1440-1443` | M: keeps 11,063 of 18,049 MW solar | Wrong zone split in PJM forecasts; the total is unaffected. This is also why bug 1 shows zero for PJM | Turn the switch on by default | PJM forecasts |
| 10 | **NWPP and SOCO cannot run a forecast.** The hourly profile file has neither region | `eia930/actuals.py:757`; `data/raw/eia-930/eia_generation_profiles.parquet` | M: `No EIA-930 data for ISO 'NWPP' in year 2024` | Two of nine regions | Add them to the profile file | None exist |

### Hindcast CO2 with the right plants (bug 3; Mt, M)

| Region | Scorer's "actual" 2023 / 24 / 25 | Correct plants | Model (latest hindcast) | 2025 error: published -> corrected |
|---|---|---|---|---|
| ERCOT | 191.4 / 191.3 / 193.6 | 157.9 / 157.6 / 160.4 | 166.8 / 161.4 / 190.2 | -2 % PASS -> **+19 % FAIL** |
| PJM | 407.1 / 420.6 / 448.7 | 263.9 / 274.0 / 295.9 | 274.7 / 276.9 / 320.3 | -29 % FAIL -> **+8 % PASS** |
| SPP | none | 109.8 / 106.8 / 116.3 | 138.4 / 136.0 / 176.0 | unscored -> **+51 % FAIL** |
| NEISO | none | 22.6 / 24.2 / 25.4 | 21.5 / 22.7 / 16.8 | unscored -> **-34 % FAIL** |

CAISO, NYISO and MISO already use the right plants. CAISO's covers only plants with stack monitors (26.1 vs eGRID 31.4 Mt in 2023), so its error is overstated, but it still fails.
Monitored plants only, so the corrected ERCOT and PJM errors may read slightly high too.
L8 gets +17 % and +9 % for the same two 2025 figures from a slightly different plant list; the verdicts agree.

### Two consequences, not separate bugs

- **Forecasts do not run the calibrated model (M).** Keeper settings differ from the forecast defaults in 62-141 fields per region. Some must differ. But measured heat rates, combined-cycle
  ratings, zonal gas basis and offer curves could carry forward and are off. Backcast accuracy therefore says little about forecasts.
- **Stored forecasts fail their own checks (M).** ERCOT, mid demand, low carbon price: average price $91 in 2026, **$4,455 in 2030**, reserve margin -25 %. PJM's margin is -9 to -16 %.
  Bugs 1, 2 and 4 all touch this; how much of it they explain needs a re-solve.

## Suggested order

Bug 3 first: no solve, and it corrects published verdicts. Then 1, 2, 4, 6, 7 and 9 together, followed by one new forecast set. Bugs 5 and 8 wait for the next keeper re-solve.

## Suspicions, not confirmed

- Some backcast mechanisms switch off silently when a clean table is missing (R, `docs/clean-data-profiles.md`). Retirements do stop with an error, correctly (M).
- `model/storage.py:379,1378` returns an empty battery or pumped-storage fleet on any zone-lookup error, with no message. I did not trigger it.
- Non-reporting coal plants in MISO, PJM and SPP use an ERCOT coal price (R, comment in `data/fuel/coal.py`). Not sized.
- MISO's measured CO2 omits 9-10 TWh a year of output with no CO2 reading (M), so its reference is slightly low.
- The carbon-capture retrofit emission rate ignores the energy penalty. Small.
- Partial-year 2025-26 plant data may enter the trailing emission-rate average.

## Checked, no defect found

Short-to-metric ton conversion (CAMPD, eGRID, RGGI prices); carbon price floor and add-on logic in nine regions; capture rate on emissions; storage efficiency; emission-cap coefficients;
stored capacity ledgers balance (their own check I4). Imports carry no CO2 in the total, by design; the exporter reports them separately.
**Not examined:** retirement and entry economics line by line, daylight-saving alignment of prices against load, and a full search for switches that do nothing.

## Fix record (2026-12-30, owner ruling on desk Q7)

Rows 1, 2, 4, 6, 7 and 9 are fixed in `4c68a210`. No solve was run. All 70 keeper cache keys are unchanged; all nine default forecast keys moved.

| Input to a plain forecast | Before | After |
|---|---|---|
| MISO solar, base year | 7.0 GW, 9.2 TWh | 20.8 GW, 40.1 TWh |
| ERCOT solar, base year | 38.0 GW, 75.1 TWh | 30.0 GW, 71.0 TWh |
| PJM solar, base year | 14.0 GW, 23.3 TWh | 18.0 GW, 30.0 TWh |
| NEISO solar, base year | 2.7 GW | 3.7 GW |
| NYISO solar, base year | 1.5 GW | 0.57 GW |
| 2026 demand | old base year | measured 2025 grown one year: ERCOT -7.0 %, SOCO -8.8 %, CAISO -2.9 %, PJM -2.6 %, MISO -2.4 %, NYISO -0.5 %, NEISO +0.3 %, NWPP +3.4 % |
| CO2 price 2050, 2026$/t | CAISO 152, NYISO 120, NEISO 132, PJM 0 | 90, 71, 78, 78 (PJM: RGGI member states only) |

- **NYISO solar:** EIA-860 lists 2,943 MW, but about 2 GW of that is community solar that NYISO demand already nets out. The fix uses the 573 MW in NYISO's market-generator registry.
- **Carbon rule:** where PJM's RGGI price and a federal price both apply, a member-state plant pays the higher of the two and every other plant pays the federal price. This answers board card D-1(c) for PJM. An explicit `carbon_price` replaces both.
- **Coal:** forward lignite and PRB rail grow at the cited 1 %/yr real rate, not at general inflation.

**Still open:** growth rates outside ERCOT are published from a 2026 base, so they carry one extra year; 2025 demand is not weather-normalised; PJM's build and CCS screens leave RGGI out because it covers only some states; Virginia re-enters RGGI from 2027 (it rejoined 2026-07-01, half a year is not represented).

**Deleted** (1,767 files, recoverable at `4c68a210`): 23 forecast folders under `results/`, the NEISO and NYISO 2026-2050 campaign outputs, 160 dashboard run files, the ERCOT probability bands and 49 forecast verdicts. The status board now says no forecast is on file, which closes NEISO's full-solve gate on leg (b).
**Kept:** hindcasts, crossovers (scored on 2023-2025), written findings, published benchmark anchors, test fixtures. Findings that quote a deleted run now point to history. Dead `.gitignore` rows for the deleted folders are left for the cleanup lane, as are four PJM hindcasts (d57, d67, d74, d78) whose verdict keys were already missing.
