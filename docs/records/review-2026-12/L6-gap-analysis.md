# L6: gap analysis against GenX, US-REGEN, ReEDS, PyPSA-USA and Sienna/PLEXOS (2026-12-30)

Labels: **[M]** measured by this lane, **[R]** read in a repo record or external source, **[I]** inferred. Code paths are under
`src/market_sim/` unless they start with `docs/`, `scripts/` or `results/`. No LP was solved for this report.

## Result

1. **Niche:** a plant-level, hourly tool for how US stack CO2 responds over 0-5 years, on a known fleet, to fuel prices, carbon prices,
   outages and load, with a public scored backcast. It is not a 2050 planner. [I]
2. **Build vs borrow:** keep the dispatch and emissions engine; **borrow capacity expansion**. Do not move the dispatch into GenX or PyPSA.
3. **The top gap is not a missing feature.** Carbon is the goal, but CO2 is not in the pass/fail verdict, and the reported CO2 score tests
   fuel mix only. The reported total is close (within 7 % in 2024-25 in 8 of 9 regions; NWPP -11 % in 2025; `results/calibration/*/metrics.json` [R]), yet the plants emitting it are
   16-29 % wrong in aggregate (2024, table B). I found no test of a *change* in CO2, which is what the owner wants to use the model for.
4. **An hourly plant-level backcast against CEMS across US regions is not unique.** Deetjen & Azevedo (2019) did it. The combination here is rarer.

## A. Comparison

This model's column is from code [M]; the others are from the sources cited in the header [R].

| | This model | GenX 0.5.0 (Dec 2026) [1] | US-REGEN v2025 [2] | ReEDS (Apr 2026 docs) [3] | PyPSA-USA 1.1.0 (Dec 2026) [4] | Sienna / PLEXOS [5] |
|---|---|---|---|---|---|---|
| Capacity expansion | Sequential one-pass entry/exit screens; entry ranked by margin under queue caps (`model/capacity_evolution/evolve.py:129`, `new_entry.py:832`) | Co-optimised LP/MILP | Co-optimised LP, with fuels | Co-optimised LP | Co-optimised LP | Not the main use of the parts reviewed |
| Foresight | One year ahead (`runner.py:706`) | Myopic or perfect | Perfect, 5-year steps to 2050 | Myopic, sequential | Myopic or perfect | Operations only |
| Time | **All 8760 h, every year** | Reduced or full | Representative segments; 8760 h in single-year mode | 33 representative periods + stress periods; full year optional | Configurable | Hourly or finer; 365 daily problems |
| Space | 47 zones in 9 regions, **each solved alone**; no Florida, TVA/Duke or desert Southwest | User-defined | 16 US regions | 90 US zones | Clustered from a nodal grid, interconnect or US | Nodal or zonal |
| Unit detail | **Plant blocks, unmerged (D1)** | Clusters, user-defined | Capacity blocks | Binned units (option: individual) | Clustered by carrier and zone by default | Individual units |
| Unit commitment | None after D4; minimum-load floors | Integer or linear clusters | Separate single-year version | None; approximations | Optional, linearised | Full |
| Transmission | Fixed limits plus known projects; no new build | Expansion; DC-OPF option | Expansion | Expansion | Expansion; power flow | Nodal network, given grid |
| Storage | Hourly state of charge; entry by value stack | Co-optimised, long-duration | Co-optimised | Co-optimised | Co-optimised | Dispatched |
| Reserves, adequacy | Reserve co-optimisation in 5 of 9 keepers; reserve margin, no loss-of-load model | Reserves + reserve margin | Reserve margin | Reserves + **PRAS** probabilistic check | Reserve margin | Reserves |
| Tax credits | OBBBA phase-outs, 45Q, 45U, 45V; **wind/solar cut-off wrong** (gap 5) | User supplies | Docs (May 2025) describe IRA terms; they predate OBBBA | OBBBA incl. safe harbour and FEOC cases | Maintained policy inputs | User supplies |
| RPS/CES, carbon | RPS row, CES premium or target, mass cap, carbon price | CO2 cap (3 forms), RPS/CES, **hourly matching** | RPS/CES, carbon policy | RPS/CES, caps, taxes | RPS/CES, regional caps | Price or limit |
| EPA CO2 rules | None. Matches the Sept 2026 repeal for existing units [6] | None built in | 2024 rule described | Switch, off by default | not checked | User supplies |
| Demand | Exogenous; electrification layer off by default | Flexible demand | **Endogenous, end-use model** | Exogenous; DR off | Demand response, sectors | Given |
| Gas supply | Fixed price path, no feedback | Fixed prices | **Endogenous fuels** | **Price responds to demand** | Gas network option | Given |
| Emissions | Stack CO2, NOx, SO2; **measured plant rates**; exact short-run marginal rate by zone-hour | Zonal CO2, imports now counted | CO2 + energy methane | CO2, CH4, N2O, CO2e, upstream option; Cambium adds long-run marginal | CO2; import factor in caps | Per unit |
| Uncertainty | Sampler exists; full bands never produced | MGA, Method of Morris | Scenarios | Scenarios; Monte Carlo | Scenarios | Scenarios |
| Validation | **7-year price, volume and plant-hour backcast**; own capacity hindcast fails (table C) | None found | None found | Build-decision hindcast 2010-16 [7] | Ships plots vs EIA-930 / GridEmissions generation and CO2 | Irish regulator publishes backcasts [8] |
| Open, runnable | Apache-2.0; free solver; bespoke inputs, 981 config fields [M] | Free solver; CSV in; PowerGenome builds US inputs [9] | BSD-style licence; needs GAMS/CPLEX | BSD-3; needs GAMS/CPLEX | MIT; Snakemake; public data | Sienna BSD; PLEXOS commercial |

## B. How good is the carbon answer today?

`scripts/render_calibration_html.py:2359-2375` multiplies the model's class MWh by "the SAME per-class CO2 intensity the benchmark used".
That is a fuel-mix check. It cannot see a wrong plant or a wrong emission rate. CO2 has been reported-only since rubric v2.9
(`docs/calibration-determination-rubric.md:674-685`). I compared modelled with actual (EIA-923 net) MWh plant by plant, at each plant's measured CO2 rate (`data/L6/plant_co2_wape.py`) **[M, 2024, matched plants only]**:

| | PJM | ERCOT | SOCO | MISO | NWPP | SPP | NEISO | NYISO | CAISO |
|---|---|---|---|---|---|---|---|---|---|
| Net CO2 error, % | -0.8 | -3.8 | -5.7 | -4.3 | -5.0 | -2.6 | 0.0 | -0.6 | -6.0 |
| Class-level absolute error, % | 2.6 | 5.7 | 10.6 | 5.3 | 13.2 | 8.6 | 3.1 | 13.2 | 8.5 |
| **Plant-level absolute error, %** | 17.7 | 16.2 | 16.2 | 19.9 | 20.4 | 25.2 | 25.7 | 27.1 | 29.3 |
| Median plant hourly r (energy-weighted) | .87 | .79 | .76 | .74 | .60 | .65 | .77 | .68 | .69 |

- Totals are good; plant-level or siting claims are not yet supported. PJM and ERCOT are the strongest regions. Both sides use the same plant rate, so **emission-rate error is still untested**. The basis also matters: on CAMPD gross-to-net
  generation, MISO moves to about -8 % and NWPP to as low as -19 % [M]. Fix one basis before publishing any figure.

## C. Why its own capacity expansion should stop

2021-2025 hindcast from a 2020 fleet, GW decided, model vs actual **[R]** (`docs/hindcast-reports/<iso>-2021-2025-realized-t1h-*.md`: CAISO/ERCOT
`d46`, MISO `d53-sectorgate-d51ratio`, PJM `d48-devintage`):

| | Wind | Solar | Gas CC | Gas CT | Storage | 2025 CO2 |
|---|---|---|---|---|---|---|
| ERCOT | 0.35 vs 12.7 | 15.9 vs 25.1 | 6.0 vs 0.24 | 3.6 vs 3.7 | 2.75 vs 13.7 | -2 % |
| CAISO | 6.0 vs 0.7 | 8.0 vs 10.5 | 3.0 vs 0 | 12.7 vs 0.14 | 0 vs 15.1 | +91 % |
| MISO | 8.0 vs 7.2 | 4.9 vs 18.6 | 4.1 vs 3.9 | 1.5 vs 1.4 | 4.0 vs 0.7 | +17 % |
| PJM | 3.0 vs 1.6 | 9.8 vs 13.1 | 8.1 vs 8.5 | 1.0 vs 0.4 | 0 vs 0.3 | do not use |

- ERCOT's CO2 pass sits on a badly wrong fleet, so it is likely offsetting errors [I]. PJM's CO2 "actual" sums whole states and overstates
  PJM by about 54 % (`scripts/score_capacity_hindcast.py:1392-1403`), so its score is not evidence either way.
- **Policy response is set by caps, not economics [R].** In the September scenario campaign the CES result was a CCS retrofit pinned near its
  3 GW/yr cap (`config/scenarios.py:6070`) in 5 of 6 regions, and new nuclear at the queue cap in 4 of 5. The record says it "does not
  identify a CES-premium elasticity anywhere except NYISO" (`docs/records/misc/FINDING-scenario-campaign-2026-09-07.md` §0).

## D. Ranked gaps

Effort: **S** = post-processing or data edit, no new solves. **M** = new code plus some solves. **L** = a multi-stage programme.

| # | Gap | Why it matters for carbon | Effort | Build or borrow |
|---|---|---|---|---|
| 1 | CO2 is ungated and scored on fuel mix only | A wrong plant or rate passes unseen | S | **Build:** modelled vs CEMS tonnes by plant, zone and hour; owner rules on a gate |
| 2 | No test of a CO2 *change* | Matching levels does not prove the response | M | **Build:** score year-on-year changes (2020 and 2022 gas swings; Virginia in RGGI 2021-23, out 2024-25) |
| 3 | Own capacity expansion fails its hindcast | Fleet mix dominates CO2 beyond about 5 years | M | **Borrow** (section F); keep announced exits and the EIA-860 pipeline |
| 4 | Imports carry zero CO2; regions are solved alone | A carbon price looks better than it is if output leaks next door; marginal rate reads 0 when an import is marginal | M | **Borrow** hourly neighbour rates (Open Grid Emissions [10]), then build consumption-based zone rates. PyPSA-USA or GenX for true leakage |
| 5 | Policy tables are out of date (below) | Forecast CO2 biased from 2028, and in PJM | S | Build the fix; **borrow** ReEDS's safe-harbour assumption |
| 6 | No long-run marginal rate | Short-run rates misstate the effect of lasting load or clean-power purchases | S, then M | **Borrow** Cambium [11] first; paired runs later |
| 7 | Stack CO2 only: no CH4, N2O, CO2e or upstream gas; biogenic CO2 set to 0 with no memo line | Needed for an inventory; methane changes coal-to-gas results | S | **Borrow** eGRID CH4/N2O rates and ReEDS upstream factors; report biogenic CO2 separately |
| 8 | Gas price ignores power-sector burn | Overstates coal-to-gas switching under a carbon price | S-M | **Borrow** ReEDS elasticities |
| 9 | No usable uncertainty range | One number implies precision that table B does not support | M | **Build**, after the speed work; start with backcast error bands |
| 10 | Bespoke inputs, 981 fields, no export or citation file | Nobody else can check it | M | **Build** an export of fleet, rates and zones to PyPSA netCDF or GenX CSV |
| 11 | No probabilistic adequacy, nodal grid or transmission build | Second-order for near-term CO2 | L | **Borrow** (PRAS, Sienna) only if a study needs it |

**Labelling error to fix with gap 7.** `results/emissions.py:33-50` calls the *fossil-only* average rate "the location-based average emission
factor". It is not. The Scope 2 Guidance defines location-based as the average intensity of the grid, with factors covering all local
generation [12]. A fossil-only rate overstates location-based Scope 2 wherever nuclear, hydro, wind or solar run. It is not a residual mix or a
marginal rate either. Report total-grid average, fossil-only average and marginal separately.

**Policy facts to correct (gap 5)** [R]

| Item | Model | Current law or programme |
|---|---|---|
| Wind/solar 45Y, 48E | Zero after 2027; comment reads "BOC before July 4, 2026 **+** in-service by Dec 31, 2027" (`config/scenarios.py:5873`, `policy/ira.py:238`) | The tests are **alternatives**: the 2027 deadline binds only projects starting after 4 July 2026 [13]. Earlier starts can qualify to about 2030. The model understates 2028-30 wind and solar |
| Notice 2025-42 (start-of-construction rules) | Not modelled | Vacated 6 June 2026; 5 % safe harbour restored [14]. Appeal status not determined |
| RGGI membership | Ends 2025, without Virginia (`config/capacity_market.py:353-361`) | Virginia back in from 1 July 2026 [15] |
| RGGI price | PJM $0 in forecasts (`policy/cap_and_trade.py:146-164`); NYISO/NEISO last auction +7 %/yr | Tighter cap to 2037 and new cost-containment reserve from 2027 [15] |
| EPA power-plant CO2 rule | None (correct for existing units) | Existing-unit and CCS standards repealed effective 16 Nov 2026; efficiency standards for new turbines remain, and repeal of those is proposed [6] |

## E. Is there something it does that others do not?

| Claim | Finding |
|---|---|
| Hourly generator-level backcast against CEMS across US regions | **Not new.** Deetjen & Azevedo's open code covers 8 NERC regions, 2014-2017, and scores CO2, SO2 and NOx [16]. The rubric's "no production-cost model publishes a backcast CO2 error" (`docs/calibration-determination-rubric.md:706`) should be withdrawn or narrowed |
| Backcast of a zonal LP across many regions | **Not new.** A PyPSA-Eur hindcast covers 35 countries, 2020-24 [17]; PyPSA-USA ships validation plots [4] |
| Emission response from plant-level history | **Not new.** EPA AVERT, 14 regions, statistical [18] |
| All together: LP prices, zonal limits, reserves, plant-hour CEMS scoring, 7 years, 9 regions, committed results, and an exact zonal CO2 dual | **No counterexample found.** That is absence of evidence from a limited search, not proof |

The best single asset is the marginal emission rate, computed as an LP dual (`model/lp/model.py:1963`), not guessed from one "marginal unit". It should be checked against AVERT and observed CEMS changes before it is promoted. **Likely users [I]:** GHG practitioners comparing average and marginal hourly rates. The Scope 2 revision is still open: the October 2026
market-based update offers an hourly-matching method beside the 2015 rules [19]. Do not build a product on one outcome.

## F. Build or borrow

| | Feed this repo's data into GenX or PyPSA-USA | Keep building here |
|---|---|---|
| For | Co-optimised builds, linked regions, storage and transmission; maintained by teams; reviewers know them; ends upkeep of about 6,000 lines of entry and exit code (`new_entry.py`, `retirements.py`) [M] | Full control; plant blocks stay as they are; reflects merchant entry, not a planner's least cost; no new language |
| Against | PowerGenome and PyPSA-USA already build US fleets from public data, so only the measured plant rates, delivered fuel, outages and scoring are new; default clustering breaks D1; Julia or Snakemake to learn; least-cost builds can miss history too (ReEDS needed adjustments [7]) | Fails its own hindcast; policy results set by caps; one person maintaining policy, cost and queue data against funded teams |

**Recommendation: borrow the fleet, keep the dispatch.** This is the ReEDS → PLEXOS → Cambium division of labour [3].

1. **Freeze** the economic entry, exit and CCS screens. Default forecasts to 0-5 years on announced exits and the known pipeline.
2. **Add one input:** an external build path by zone, year and technology, assigned to plants without merging blocks. I found no such input today.
   Start with published ReEDS Standard Scenarios. The site still listed the 2024 edition when checked [11], which predates OBBBA, so use it
   only to prove the link.
3. **Then run PyPSA-USA** for current-law builds. It is Python, MIT-licensed, can run on HiGHS (its default config is Gurobi) and has US data. Choose GenX instead if
   hourly matching or transmission build is the main question.
4. **Run one region-year in PyPSA-USA operations mode** as an independent check on this dispatch.
5. **Publish** plant CO2 rates, scored backcast and zonal marginal rates as open data. That is likelier to be used than the forecast.

**What would change this:** if gap 2 shows the model gets the *direction or size* of CO2 changes wrong, stop at the learning tool and use
PyPSA-USA or Cambium directly. If PyPSA-USA matches plant-hour CEMS as well as this model does, the case for a separate dispatch engine also falls.

**Not determined:** whether Notice 2025-42 was appealed; any Cambium release after 2024; the full Deetjen & Azevedo error tables (paywalled; code
read instead). The PLEXOS/Sienna column rests on
public summaries and general knowledge, not a feature-by-feature check. "None found" for GenX and US-REGEN validation does not mean none exists.

## Sources

[1] [changelog](https://raw.githubusercontent.com/GenXProject/GenX.jl/main/CHANGELOG.md), [policies](https://genxproject.github.io/GenX.jl/stable/Model_Reference/policies/) · [2] [docs](https://us-regen-docs.epri.com/v2025/approach/electric-fuels-model.html), [repo](https://github.com/epri-dev/US-REGEN) · [3] [docs](https://reeds-model.github.io/ReEDS/model_documentation.html), [repo](https://github.com/ReEDS-Model/ReEDS) · [4] [release notes](https://pypsa-usa.readthedocs.io/en/latest/release-notes.html), [repo](https://github.com/PyPSA/pypsa-usa) (`workflow/rules/validate.smk`) · [5] [PowerSimulations.jl](https://github.com/Sienna-Platform/PowerSimulations.jl) · [6] [Federal Register, 17 Sep 2026](https://www.federalregister.gov/documents/2026/09/17/2026-19071/)
[7] [Cole & Vincent 2019](https://www.osti.gov/biblio/1505552) · [8] [SEM-25-010](https://www.semcommittee.com/files/semcommittee/2025-03/SEM-25-010%20SEM%20PLEXOS%20Model%20Validation%202024-2032%20Backcast%20Report.pdf) · [9] [PowerGenome](https://github.com/PowerGenome/PowerGenome) · [10] [Open Grid Emissions](https://github.com/singularity-energy/open-grid-emissions) · [11] [Cambium](https://www.nlr.gov/analysis/cambium), [Standard Scenarios](https://www.nlr.gov/analysis/standard-scenarios) · [12] [Scope 2 Guidance](https://ghgprotocol.org/sites/default/files/2023-03/Scope%202%20Guidance.pdf)
[13] [26 USC 45Y(d)(4)](https://www.law.cornell.edu/uscode/text/26/45Y), [EY](https://taxnews.ey.com/news/2025-1709) · [14] [KPMG](https://kpmg.com/us/en/taxnewsflash/news/2026/06/court-vacates-notice-2025-42-eliminated-safe-harbor-construction-wind-solar.html) · [15] [RGGI](https://www.rggi.org/sites/default/files/Uploads/Press-Releases/2026_04_29_VA_Welcome_Statement.pdf), [ICAP](https://icapcarbonaction.com/en/news/virginia-rejoins-rggi) · [16] [paper](https://pubs.acs.org/doi/10.1021/acs.est.9b02500), [code](https://github.com/tdeetjen/simple_dispatch) · [17] [PyPSA-Eur hindcast](https://arxiv.org/html/2606.16486) · [18] [AVERT](https://www.epa.gov/avert) · [19] [GHG Protocol, Oct 2026](https://ghgprotocol.org/sites/default/files/2026-10/S2-Market-Based-Method-Update-20261006.pdf)
