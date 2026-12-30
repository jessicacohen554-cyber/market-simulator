# L3: critical review by a sceptical power-system modeller (2026-12-30)

## Verdict

**More than a toy, not yet a tool.** The dispatch engine is a correct, standard hourly zonal LP that a professional
would recognise, and it shows real skill at the one thing that drives US power-sector carbon: coal/gas switching.
Everything built on top of it is weaker. It is a heavily tuned backcast instrument whose carbon score does not
measure the model's own carbon, and its capacity-evolution forecast mode has failed all seven regional hindcasts.

- **Potentially useful** for: annual coal/gas/CO2 response in PJM, MISO, SPP and ERCOT, once items 1-5 below are tested.
- **Do not use today** for: absolute forecasts, capacity expansion, price levels or investment value.
- Nobody outside the project should be shown a "3% CO2 error" as evidence of forecast skill. It is not that.

Labels: **M** measured (I ran it, or read it out of a committed result file), **R** a repo record says so, **I** inferred.
Scripts: `docs/records/review-2026-12/data/L3/`. No solve was run. D3 respected: no deduction for outage overlays.

## Fitness by use

| Use | Rating | Evidence | What would change it |
|---|---|---|---|
| Backcast emissions, annual, per region | **Usable with caveats** | Mean CO2 error 0.8-6.1% by region, but on a flattering metric (flaw 1). On plant-level rates: ERCOT -8/-10% (2019/20), CAISO +11/+21/+12% (2019-21), PJM -1 to +4% (M) | Score the model's own plant-level CO2 and gate on it |
| Near-term what-if, fixed fleet (gas price, small carbon price, coal closure) | **Promising, unproven** | Year-to-year coal-share changes track actuals: correlation 0.97-0.99 in PJM, MISO, ERCOT, SPP (M). But the swing is too large (flaw 2) and same-year inputs help | A frozen recipe with forecast inputs reproducing 2020 to 2022 and 2025 to 2026 swings |
| Policy scenarios (carbon price, CES, RPS) | **Direction only** | Right sign and channel; sizes set by build and retrofit caps and by an over-responsive coal stack (R) | Base case that passes its own checks, then a comparison with a published study |
| Long-run capacity expansion | **Not fit** | All seven hindcast regions fail; ERCOT base case sheds 12.9% of load in 2030 (M) | Replace the step with a co-optimised investment model, or take the fleet from one |
| Price forecasting | **Not fit** | Daily price swing in the seven priced markets is 24-67% of actual in 2022-25, except CAISO (71-82%); price tail mostly missing (M) | Not worth pursuing for a carbon goal |

## What is good

| # | Strength | Evidence |
|---|---|---|
| 1 | **Formulation is correct and standard.** Zonal balance, transport-model flows, cyclic storage, reserves, hydro and fuel budgets, load shedding at VOLL, full 8760 h | `src/market_sim/model/lp/rows.py:1418`, `lp/costs.py:14` (M) |
| 2 | **Carbon accounting avoids a classic error.** Offer multipliers move the bid only; the CO2 adder and booked CO2 use each plant's physical rate | `data/fleet/legacy_bins.py:304`, `data/fleet/assembly.py:1640-1665` (M) |
| 3 | **Switching skill is structural, not only tuned.** Two regions are a natural ablation: SOCO has **0** of 48 offer bands off 1.0 and NWPP 8 of 48, yet they pass 42/44 and 59/60 class-mix cells, and still get direction right (correlation 0.82, 0.86) | `run_config.json` in `results/calibration/{closeout_soco_3,nwppnext27}_span` (M) |
| 4 | **It beats simple nulls where coal matters.** CO2 error, model vs "last year's intensity on this year's actual fossil TWh": PJM 2.2 vs 4.5%, MISO 2.2 vs 4.7%. It ties or loses in ERCOT, SOCO, NWPP, CAISO, NEISO | `data/L3/resp.py` (M) |
| 5 | **It grades itself honestly.** Its own rubric reads NOT-YET for 7 of 9 regions, and its own records contain most of the problems listed here | `scripts/calibration_verdict.py` run on all nine keepers (M) |

## What is wrong, ranked by effect on carbon answers

| # | Flaw | Evidence | Consequence |
|---|---|---|---|
| 1 | **The headline CO2 number is not the model's CO2.** It is model TWh by class times that same year's *measured* class intensity. Rate errors and wrong-plant errors cancel by construction. CO2 was also dropped from the scored rubric on 2026-07-27, so the target quantity is not gated | `scripts/render_calibration_html.py:1067, 2373`; `scripts/calibration_verdict.py:153-165` (M) | The owner's goal has never been a pass/fail test |
| 2 | **Coal/gas over-responds.** Slope of modelled on actual yearly change in coal share: SPP 1.67, ERCOT 1.27, NWPP 1.23, PJM 1.19, MISO 1.12, SOCO 1.05. It is worse in forecast machinery: 2024 to 2025 CO2 change, model vs actual, ERCOT +29 vs +3 Mt, MISO +58 vs +20, PJM +43 vs +24, SPP +40 vs +10 | `data/L3/resp.py`, `data/L3/hindcast_response.py` (M). Six yearly changes per region, so slopes are rough; the hindcast figures also contain fleet error | Abatement from a gas or carbon price is likely **overstated** (I) |
| 3 | **The forecast base case is not credible.** Reference case 2026 CO2 vs 2025 actual: PJM 373 vs 298 Mt, MISO 369 vs 307, ERCOT 214 vs 177, a 20-25% jump in one year, only partly from assumed load growth; NEISO goes the other way, 16 vs 25. ERCOT then sheds 0.06% of load in 2026 and 12.9% (127 TWh) in 2030, reserve margin -25%. PJM, MISO and CAISO also miss their adequacy checks | `results/scn-campaign-load-2026-09-06/_rollup/campaign_emissions_by_iso.csv`; `frontend/data/hindcast/ercot-2026-2030-scn-campaign-load-2026-09-06-ref.json` checks I3, I12 (M) | Policy deltas in those regions are measured from a broken baseline. NYISO and NEISO do pass the structural checks |
| 4 | **Capacity evolution has no demonstrated skill** (next table) | `docs/hindcast-reports/` | Long-run carbon is mostly fleet, so long-run carbon is unknown |
| 5 | **Backcast and forecast are not the same model.** Same LP, different inputs: measured outages, delivered fuel, same-year plant rates and, in five regions, wind/solar pinned to delivered output are swapped for statistical or prior-year values. With overlays off, failed criteria rose ERCOT 2 to 7, PJM 2 to 8, MISO 4 to 11 | `docs/statistical-mode-results-2026-07.md`, cross-ISO table (R; July keepers; the switch also removes some floors) | Backcast accuracy cannot be quoted for a forecast |
| 6 | **Some economic idling is labelled as outage** (section below) | `scripts/lib/outage_detect.py:90, 132` | Part of the coal/gas split is supplied, not decided |
| 7 | **Same-year coal deliveries bound coal burn in ERCOT and SOCO** (not covered by D3). Deliveries nearly equal burn over a year. The module's own header calls them "inadmissible"; a later function reads them under an owner decision | `src/market_sim/data/coal_fuel_inventory.py:61-64` vs `:769` (M) | Coal and CO2 in those two regions are partly pinned |
| 8 | **ERCOT coal offers barely see the coal price.** Mid-range tranches sit at measured offer levels that do not move with fuel | `src/market_sim/data/fleet/legacy_bins.py:860-1130` (M) | ERCOT coal-price what-ifs are muted; the carbon adder still works |
| 9 | **The benchmark has impossible values.** SPP peaker "actual" intensity is 5.36 (2019) and 6.76 (2020) t/MWh; normal is 0.5-0.65. That lifts SPP "actual" 2020 to 169 Mt against about 119 in 2021. CAISO steam gas 1.15-2.92 is also wrong | `frontend/data/backcast/bench/{SPP,CAISO}/*.json.gz`; `src/market_sim/data/egrid.py:464` has no range check (M) | SPP 2019-20 scores are meaningless |
| 10 | **Flat heat and emission rates.** One average rate per plant: no part-load penalty, start-up CO2 only reported | `data/fleet/campd_bins.py:978`, `results/emissions.py:116` (M) | Small annually; matters for high-renewables cases (I) |

### Capacity evolution

A once-a-year screen: candidates are ranked on the previous year's prices and built, best margin first, up to a
regional queue cap (`capacity_evolution/new_entry.py:1054, 1650`). This is a recognised heuristic (agent-style, not
least-cost), not equivalent to GenX or US-REGEN co-optimisation. 2021-2025 hindcast (M, from the reports):

| Region | Retired GW, model / actual | Largest build misses, model / actual GW | CO2 2025 error vs eGRID |
|---|---|---|---|
| ERCOT | 0.0 / 2.3 | wind 0.4 / 12.7; storage 2.8 / 13.7; gas CC 6.0 / 0.2 | +8% |
| CAISO | 3.1 / 0.3 | gas CT 12.7 / 0.1; storage 0.0 / 15.1 | +60% |
| PJM | 15.3 / 15.1, but wrong units: coal 5.6 / 10.3, gas steam 9.5 / 2.7 | solar 9.8 / 13.1 | +8% |
| MISO | 9.8 / 17.4 | solar 4.9 / 18.6 | +15% |
| SPP | 0.7 / 2.0 | wind 0.0 / 11.0 | +49% |
| NYISO | 1.5 / 1.7 | gas CC 2.0 / 0.0 | -27% |
| NEISO | 4.4 / 5.0 | gas CC 2.0 / 0.0; storage 0.0 / 0.6 | -31% |

- PJM's total retirement "pass" is a coincidence: only 15.5% of its economically retired MW was at a plant that closed.
- The reports' own PJM CO2 error (-29 to -34%) is wrong in the model's disfavour: the "actual" is a 13-state sum about
  54% too large (R, `FINDING-capx-d5-crossover-co2-2026-08-30.md` section 2.3). I used the eGRID regional benchmark
  above; model and benchmark differ slightly on behind-the-meter generation.
- Missing storage and wind is not random. The flat price shape removes the revenue that would build them (I).

### Outages: is economic idling mislabelled? Yes, materially, for coal

A down-spell counts as an outage if it covers 24 high-load hours *of its own 60-day window*, or is a full stop of 5
days or more. A coal unit parked for a cheap-gas spring meets both. Tests (M, `data/L3/outage3.py`):

| Check | Result |
|---|---|
| SPP coal, model windows vs SPP's published coal outages (which already include reserve shutdown) | Model higher every year, **+14% to +59%**, most in cheap-gas 2020, 2023, 2024. Gas shows no such bias (-19% to +31%) |
| PJM fossil windows vs PJM published outages for *all* fuels | 47 vs 29 GW in 2020; 38 vs 33 in 2024; equal by 2025 |
| PJM coal | 39-49% of coal capacity out on average; 7-16 GW of it in spells of 60 days or more |

Caveat: some PJM units are mothballed and outside PJM's own count, so not all of the gap is idling. A merit-order
guard exists but SPP's derivation has it off and among keepers only NYISO sets the switch. This is a derivation defect,
not an objection to overlays. It bites in forecasts: remove the windows and the parked coal runs, which fits flaw 2.

## Structure or tuning?

| Question | Answer |
|---|---|
| How many fitted parameters? | The keepers declare their offer curves as fitted to the scored years, 67-107 numbers per region, about 740 in all. That overstates it. Of the 392 band multipliers, **271 differ from 1.0**: SPP 44, CAISO 42, MISO 42, NEISO 40, NYISO 35, PJM 32, ERCOT 28, NWPP 8, SOCO 0 (M) |
| Held-out test? | None. The ledgers say so, and the holdout regime was removed on 2026-09-09 (R) |
| Do prices mean what they claim? | They are true LP duals, but of *bids*, not costs. PJM coal's low blocks carry multipliers of 0.51-0.82, ERCOT peaker top blocks 13.15 (M). Read them as "calibrated offers", never as marginal cost |
| Do bids change carbon? | Yes. The scored run dispatches on bids (`src/market_sim/pipeline/solve.py`), so price tuning moves coal and gas TWh |
| Do floors? | Little for coal and CC (0-15% forced). Heavily for peakers: MISO 32-99%, SOCO gas steam 36-54% (M). Small in carbon |
| So how much is structure? | Total CO2 is largely constrained by fixed load, nuclear, hydro, CHP and often wind and solar. Annual volumes look **mostly structural** (strength 3); prices **mostly tuned**. No ablation proves the split (I) |

Complexity is itself a finding: about 206,000 lines of source, 949 config fields and a different commitment mechanism
in nearly every region. No outside referee could audit that, and neither can its owner.

## What someone trusting it would get wrong

1. Quote a backcast CO2 error as forecast accuracy.
2. Overstate coal-to-gas abatement from a carbon price, or the rebound when gas gets expensive.
3. Take ERCOT 2028-2030 carbon, which is limited by blackouts, as a scenario result.
4. Conclude that policy X "builds no renewables" when the build screen, price shape or a cap decided it.
5. Value batteries or peakers on its prices.

## What a referee would demand first

| # | Demand | Cost | Pass means |
|---|---|---|---|
| 1 | Report CO2 from the model's own plant dispatch and rates, fix flaw 9, and make it a gate with thresholds set beforehand | No solve | The stated goal is finally scored |
| 2 | Frozen recipe, **forecast inputs**, on past years with big gas swings (2020, 2021, 2022) and then 2026; compare with last-year and simple regression nulls | About 1 run per region-year | Beats nulls on CO2 *change*, slope 0.8-1.2 |
| 3 | Ablation: all offer bands at 1.0, same years | Same | Shows what tuning buys. If volumes hold, delete the bands |
| 4 | Re-derive outages with the merit guard on; check against SPP and PJM published outages | No solve to derive, then re-run | Coal outages within about 10% of published, no cheap-gas bulge |
| 5 | Fix the 2026 starting point: load path and the one-year CO2 jump | Mostly data | 2026 close to 2025 plus explained drivers; no shedding |

**If 1-3 pass**, this is a credible fast dispatch and emissions tool for fixed-fleet questions, with the fleet taken
from a published expansion study. **If 2 fails**, it was a good learning project and should stop there. I would not
spend more on in-sample calibration, price fit or the capacity-evolution step before that test.

## Not determined

Whether the over-response comes from idling windows, missing contracts and minimum takes, or offer bands: this needs
solves. How overlays-off behaves on today's keepers: only July results exist. Reserve co-optimisation got a light read.
