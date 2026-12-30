# Model review desk (opened 2026-12-30)

One page. The orchestrator keeps it current; every lane writes one report beside it.

**Goal (owner):** a fast system model with an accurate backcast, usable for how carbon emissions respond to
market and policy changes. **Verdict so far:** salvage the engine, freeze calibration, cut hard, then test
forecast skill before spending more.

## Owner rulings

| # | Date | Ruling |
|---|---|---|
| D1 | 2026-12-30 | **Do not merge or aggregate plant blocks.** It was tried and was not accurate enough. |
| D2 | 2026-12-30 | **Parallel solving is approved** as the speed direction. |
| D3 | 2026-12-30 | **Measured outage overlays in a backcast are accepted practice.** Not a deduction, caveat or criticism. |
| D4 | 2026-12-30 | ~~Kill the MILP~~ (replaced by D5) (unit commitment and its RUC stage). Git history and the dated records keep the evidence. |
| D5 | 2026-12-30 | **Archive the MILP; do not remove the code.** It stays in place, off by default, with no further development. |
| D6 | 2026-12-30 | **Backcast price and fuel mix must stay accurate, alongside CO2.** Any new rubric keeps all three as pass/fail. |

## Lanes

| Lane | Owner task | Report | Changes code? | Status |
|---|---|---|---|---|
| L1 cleanup map | 1 | `L1-cleanup.md` | no | done, spot-checked |
| L2 speed | 2 | `L2-speed.md` | no | done, spot-checked |
| L3 critical review | 3 | `L3-critical-review.md` | no | done, spot-checked |
| L4 bugs and LP health | 4, 5 | `L4-bugs-lp-health.md` | no | done, spot-checked |
| L6 gap vs GenX / US-REGEN | 6 | `L6-gap-analysis.md` | no | done, spot-checked |
| L8 benchmarks and skill | 8 | `L8-benchmarks.md` | no | done, spot-checked |
| L9 2026 data | 9 | `L9-data-2026.md` | no | done, spot-checked |
| LK MILP archive | 4 | `LK-milp-archive.md` | labels only | done: removal reverted, code kept and marked archived (D5) |
| L7 documentation | 7 | written last, after the cuts | docs only | waiting |

## Order

1. Audit lanes in parallel. 2. Desk checks the findings. 3. Owner go/no-go on the forecast-skill
test (PRECOMMIT first). 4. Fixes, archive and speed work. 5. Documentation.

## Rules for every lane

- Obey `CLAUDE.md` and the rulings above. Audit lanes write **only** their own report file (and a `data/<lane>/`
  folder beside it for scripts or small tables). No commits, pushes, PRs, GitHub posts or new agents.
- No full-year (8760 h) solve on this box (rule 32). Small test problems and the test suite are fine. Several lanes
  share 4 cores and 15 GB: at most 2 processes and about 3 GB each; never load all of `data/raw`.
- Report: **at most 150 lines**, result first, tables over prose, ranked by value. Cite `file:line` or a source URL
  for every claim. Label each claim **measured** (you ran it), **read** (a repo record says so) or **inferred**.
- Repo records, including this desk, were written by earlier AI sessions. Check them; do not trust them.
- "Nothing found" and "could not determine" are valid results. Do not pad and do not soften.

## Desk checks

| Lane | Claim checked | Result |
|---|---|---|
| L3 | The scored CO2 is model TWh x same-year measured class intensity, not the model's own CO2 | confirmed: `_fossil_co2`, `scripts/render_calibration_html.py:1065`, called with the benchmark's intensity |
| L3 | SPP 2019-20 "actual" CO2 is corrupt | confirmed: 169-182 Mt against 119 Mt in 2021, on similar fossil TWh. The desk's first 3.4 % / 7.3 % / r 0.93 figures included these years and used the flattering metric; do not quote them |
| L3 | ERCOT forecast reference case sheds 12.9 % of load in 2030 | confirmed: invariant I3 FAIL, 127 TWh unserved, reserve margin -25 % |
| L3 | Response slopes and outage-window idling | not yet checked by the desk |
| L6 | Plant-level CO2 absolute error 16-29 % in 2024 (net 0 to -6 %) | confirmed: script re-run, same table |
| L6 | Fossil-only rate labelled as the Scope 2 location-based factor | confirmed: `src/market_sim/results/emissions.py:47` |
| L6 | Wind/solar credits end after 2027 for every project; Virginia missing from RGGI | confirmed in code (`scenarios.py:5870`, `capacity_market.py:353`); the outside sources (KPMG, ICAP) say what the report says |
| L6 | "Imports carry zero CO2" | **narrowed:** true for the main total and for regional isolation, but the exporter does write a separate `import_co2_mt_reported` line, mostly at a default factor |
| L9 | 2025 scored on the final EIA-923: 51 pass, 3 fail, NYISO CALIBRATED to NOT-YET | confirmed: script re-run. Not adopted; rubric change needs an owner ruling (rule 37) |
| L9 | SPP 2026 availability | open: the folder-listing call was denied by the permission check. Not retried; needs the owner |
| L8 | SPP 2019-20 CO2 actual about 50 Mt too high (plant 2953 output fault) | confirmed: EIA-923 shows 1.18 TWh in 2019 |
| L8 | Corrected CO2: model 3.3 % vs 5.9 % last year vs 2.8 % price rule (52 region-years) | table reproduced from `baselines.csv`. **Narrowed:** the 2.8 % rule borrows the model's own fossil total, so it is a test of the dispatch split, not a stand-alone alternative to the model |
| L4 | Forecast solar cut by the 2024 construction ramp: MISO -32 %, NYISO -22 %, ERCOT -16 % | confirmed: script re-run, and the totals equal the stored 2026 runs |
| L4 | Forecast starting fleet stale: MISO solar 7.0 vs 20.8 GW, ERCOT 38.0 vs 30.0 GW | confirmed: script re-run |
| L4 | Transmission losses generated twice in PJM, CAISO, NYISO (0.3-1.3 %) | energy gap confirmed from the keepers; the cause was not separately checked |
| L4 | Carbon prices escalate at a nominal 7 % in a constant-dollar model | confirmed in code |
| L4 | One-week hand checks of the LP; demand base; leap-day slip | not re-run by the desk |
| LK | MILP code restored | confirmed: every file outside this folder equals `bdd6f34e` before the archive labels were added |
| L1 | The README backcast command crashes: `coal_sync_ensemble_level` is registered but `solve_and_persist` does not accept it | confirmed; it is the only such flag. Not fixed yet |
| L1 | `run_capacity_hindcast.py --help` crashes | confirmed. Not fixed yet |
| L1 | 1.1 GB of `docs/` is MILP parquet | confirmed: 1,119 MB |
| L1 | Trial cut of probes and records, 24-hour ERCOT match | not re-run by the desk |
| L2 | Months in parallel plus one full-horizon finish reaches the same optimum in 36-53 % of P0 time (8 regions, 3 months) | code and run log read: the finish re-prices every dropped column, so it is exact by construction. Not re-run by the desk. The 2-3x full-year gain is inferred |

## Waiting on the owner

| # | Decision |
|---|---|
| Q1 | Score 2025 as a final year (NYISO becomes NOT-YET) |
| Q2 | Adopt the five-metric rubric with the model's own CO2 first (L8) |
| Q3 | Freeze the in-house build and retirement logic; borrow fleets from ReEDS or PyPSA-USA |
| Q4 | Weekly capture of ERCOT wind/solar potential: **approved 2026-12-30 and running** (`scripts/data/capture_ercot_wind_solar.py`) |
| Q5 | Free keys for PJM and ERCOT; approve the SPP listing; PJM republishing terms |
| Q6 | Go/no-go on the forecast-skill test in L8 (18 region-year solves plus 15 outage draws) |
| Q7 | **Ruled and done 2026-12-30.** Forecast inputs fixed (`4c68a210`), stored 2026+ forecasts deleted. Record: L4, "Fix record". New forecasts need solves, which need the owner's OK |
| Q8 | Create a GitHub tag on commit `bdd6f34e` (e.g. `archive-2026-12`) before anything is archived; agent sessions cannot push tags |
| Q9 | Remove from the current tree: the MILP parquet (1.1 GB), 940 one-off probes, old session records. Kept in history under the tag |
| Q10 | Which calibration-process rules to retire. Desk view: keep rules 20, 21 and 23, which guard against overfitting |
| Q11 | Merge to `main` through a PR |
| Q12 | Allow warm starts again (turned off 2026-09-19), so the L2 full-year speed test can run |
