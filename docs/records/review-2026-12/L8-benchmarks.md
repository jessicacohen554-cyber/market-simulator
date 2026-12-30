# L8: are the benchmarks fair, and how well did the model do? (2026-12-30)

No solves. Committed keepers, `data/raw`, and the scripts in `data/L8/`. **M** = I measured it, **R** = a repo record or source says so, **I** = inferred.

## Answer

1. **Backcast CO2 error is 3.5 % on average** (61 region-years; 47 within 5 %, 54 within 7 %) (M). On the 52 years that have a prior year it is
   **3.3 % against 5.9 % for "same as last year"**. The difference is -2.6 points (95 % interval -4.2 to -1.0). The desk's 7.3 % for last year was inflated by a bad benchmark.
2. **It does not beat a cheap rule on annual CO2.** Last year's fuel split plus one pooled gas/coal price response, given the model's own fossil total,
   scores 2.8 %. The model wins 18 of 52. The difference (+0.5) is not statistically clear.
3. **The fuel split is where the model has skill.** Coal's share of fossil output is off by 2.5 points, against 4.4 for last year's split and 3.2 for the price rule (six regions with coal; it wins 28 and 24 of 36; both gaps are statistically clear, the second only just).
   About half of the CO2 error comes from the fossil *total*: rescaled to the actual total, model error falls from 3.3 % to 1.7 %.
4. **Forecast skill is not shown.** The only forecast-mode runs (July-August configurations, not the current keepers) average 9.0 % CO2 error against 4.7 % for last year.
5. **Five benchmarks are wrong or on the wrong footprint** (next table). The model looked worse than it is in SPP 2020 and in the PJM hindcast.

## Benchmarks that are wrong

| # | Benchmark | What is wrong | Size | Fix |
|---|---|---|---|---|
| 1 | SPP CO2 actual, 2019 and 2020 | eGRID net output for plant 2953 is about 1 % of EIA-923's (13,103 vs 1,182,771 MWh in 2019), so its rate is 47-51 t/MWh and the peaker class reads 5-7 t/MWh (M) | 181.5 / 168.6 Mt stored; 132.7 / 117.8 from fuel burned, 125.7 / 112.9 from CEMS. The "+20.7 %" SPP 2020 miss is really -3 % | Reject plant rates above ~1.5 t/MWh, or use fuel burned |
| 2 | Hindcast CO2 actual, PJM and ERCOT | Sums whole states: 12 for PJM, all of Texas (`score_capacity_hindcast.py:66-69`; its own label admits it, `:1395-1402`) (R, M) | PJM published -33/-34/-29 % becomes **+4/+1/+9 %**; ERCOT -13/-16/-2 % becomes **+4/+1/+17 %** (2023/24/25, CEMS for the plants in the region) | Use the plant list, as MISO already does |
| 3 | NWPP coal generation actual | Rescaled to EIA-930, which is low there. EIA-923 says 65.0 TWh in 2019, CEMS 70.1 gross; the scored actual is 56.4 (M) | 6-13 % low every year. The CO2 score uses unscaled EIA-923, so the model reads *high* on fossil volume and *low* on CO2 | Keep EIA-923 where CEMS supports it |
| 4 | Combined heat and power (CHP) basis | Documented as full-plant burn. eGRID's `PLCO2AN` is already adjusted for CHP, so only ERCOT (CEMS override) is full-plant (M) | Stored actual is below full burn by 7-20 % in CAISO, 8-11 % in MISO, 8-13 % in NEISO, 9-12 % in NYISO; ERCOT is within 2 % | One stated basis for all regions |
| 5 | 2025 CO2 actual | Uses 2024 plant rates, though final 2025 EIA-923 fuel is on disk (R: L9; M: rebuilt here) | Under 1 % except where row 4 applies | Fuel burned x EPA factor |

Smaller: Huntington Beach (335) in CAISO 2020-22 (0.5-1.5 Mt) and Chalk Point (1571) in PJM 2021 (0.9 Mt) have the same rate fault as row 1 (M).

## Scorecard by region

CO2 error in %, against the corrected actual (EIA-923 fuel x EPA factor). The 90 % intervals resample years within a region, so with 5-7 years they are rough.
"Last year", "price rule" and "won" use years that have a prior year. "Coal" is the coal-share error in points, model / last year.

| Region | Years | CO2 error (90 %) | Bias | Worst | Last year | Price rule | Won vs last year | Coal | Price error (90 %) | Daily price swing vs real | Read |
|---|---|---|---|---|---|---|---|---|---|---|---|
| NEISO | 7 | 1.1 (0.6-1.7) | -0.3 | -2.9 | 3.6 | 0.8 | 5/6 | – | 2.9 (1.8-4.2) | 33 % | Good; little coal, so an easy CO2 test |
| NYISO | 5 | 1.5 (0.8-2.1) | -0.7 | -2.7 | 6.6 | 0.9 | 4/4 | – | 3.1 (1.2-5.2) | 55 % | Good; same remark |
| SPP | 7 | 2.1 (1.4-2.6) | +0.1 | -3.1 | 7.0 | 2.5 | 6/6 | 5.2 / 6.4 | 10.5 (6.5-15.5) | 42 % | CO2 good, partly by offsetting: coal share is off 5 points |
| PJM | 7 | 2.2 (1.4-3.0) | +2.2 | +3.8 | 7.2 | 3.7 | 5/6 | 1.2 / 4.4 | 6.5 (3.1-10.4) | 33 % | **Best evidence of real skill** |
| ERCOT | 7 | 3.0 (1.7-4.4) | -3.0 | -6.9 | **1.9** | 1.2 | 1/6 | 1.1 / 2.4 | 9.0 (4.8-13.9) | 75 % | Split good; CO2 loses to last year because real CO2 barely moved |
| MISO | 7 | 3.2 (2.3-4.0) | -3.2 | -5.2 | 8.0 | 3.1 | 5/6 | 2.1 / 5.6 | 6.1 (4.6-7.7) | 32 % | Good, with a steady low bias |
| SOCO | 7 | 5.6 (4.3-6.9) | -5.6 | -8.4 | 6.8 | 2.5 | 3/6 | 1.9 / 3.6 | 7.0 (4.6-9.3) | – | Always low; no better than last year |
| CAISO | 7 | 5.6 (3.5-7.8) | +0.6 | +11.6 | 7.0 | 6.3 | 2/6 | – | 8.3 (6.8-10.1) | 76 % | 2020-21 about 10 % high, 2023-25 low |
| NWPP | 7 | 6.5 (4.6-8.6) | -6.5 | -11.4 | 4.9 | 3.8 | 2/6 | 3.3 / 4.0 | 8.8 (0.8-16.7) | – | Weak; see row 3 above |
| **All** | **61** | **3.5** | | | **5.9** | **2.8** | **33/52** | **2.5 / 4.4** | **6.9** | | |

- **Trend is good in-sample:** model and actual yearly CO2 change agree with r = 0.91 in percent terms, slope 1.05, right sign in 50 of 52 (M). L3 finds coal *share* over-responds (R).
- **2019-21 is worse than 2022-25:** 4.7 % vs 2.7 %. 44 of 61 errors are negative, and ERCOT, MISO, SOCO and NWPP are low in every year (M).
- **Plant rates do not change this:** each plant's own prior-year rate gives 3.1 % instead of 3.3 % on the same 52 years (M). So the shared emission rate (next table) is a design flaw, not a hidden large error.
- **Plant-level CO2 is much looser:** 16-29 % absolute error in 2024 (R: L6, re-run by the desk). Do not use the model for single plants.

## Is each yardstick fair and independent?

| Scored quantity | Source and basis | Independent of inputs? | Verdict |
|---|---|---|---|
| Class generation (C1, C2) | EIA-923 net, behind-the-meter CHP removed, scaled to EIA-930 when >3 % apart (`render_calibration_html.py:246-380`) | Mostly. Wind, solar, biomass, nuclear and hydro follow actuals, so the fossil *total* is largely given. The split is the test | **Fair for the split**; wrong in NWPP |
| CO2 (C5a) | Model class TWh x the **same-year actual class rate**, same rate on both sides (`:1067-1086`, `:2373`) | **No.** It cannot see an emission-rate error or a wrong plant | Volume score only; replace |
| CO2, coal supply | ERCOT and SOCO coal is capped by same-year deliveries, close to annual burn (R: L3 flaw 7) | **No**, for coal in those two regions | Disclose; run without it |
| Mean price (C3a) | Real-time, load-weighted. Zonal in ERCOT, PJM, MISO, NYISO; one hub in CAISO, NEISO, SPP | Yes, but offer bands are tuned on it (rule 1) | Fair; the error is **in-sample** |
| Mean price, SOCO and NWPP | SOCO: utility-reported system lambda (a cost). NWPP: imbalance price from June 2023 | Yes | Not market prices; do not pool with the rest |
| Price shape (C3b) | Monthly real-time means | As above | Fair but lenient: it misses the flat daily swing |
| Price tail (C3c) | Hours over a threshold, real-time, vs a perfect-foresight model | Yes | Unfair pairing: a perfect-foresight model is closer in concept to the day-ahead market. Report only |
| Hourly dispatch (C4) | EIA-930 hourly by fuel; the repo says its coal/gas split is off 7-21 TWh/yr (`:206`) | Weak: hourly demand, wind and solar are inputs | **Little information.** Raw demand less wind, solar, nuclear and hydro alone gives r = 0.78-0.99 for gas and 0.81-0.94 for coal outside CAISO; the pass mark is 0.70 (M) |
| Hindcast fleet (GW) | EIA-860 | Yes | Fair |
| Hindcast CO2 | CEMS by state or plant; none for NEISO or SPP | Yes | **Wrong footprint** in PJM and ERCOT |

Measured outages are accepted practice (D3) and count against nothing here. Corrected hindcast CO2 for the rest, 2023/24/25 vs CEMS (M): MISO +9/+5/+17, NYISO -12/-14/-32,
CAISO +39/+63/+95, NEISO -3/-5/-32, SPP +26/+27/+51. By 2025, CO2 with the model's own fleet is off by 17 % or more in six of these seven regions; only PJM (+9) holds.

## The rubric

- **Outside anchors exist for price only.** Mean price ±10 % sits between the Irish regulator's ±5 % criterion and NYISO's accepted -2 to -17 % (R: `rubric-v2-benchmark-memo-2026-07.md:54-57`).
  By the rubric's own table, class mix, tail hours, hourly r and CO2 have no published backcast comparator (`calibration-determination-rubric.md:1305-1322`).
- **Amendments moved verdicts both ways, but more often looser** (R, §9). About 20 versions in three months. Looser: class band 1 to 2 % of load, price 5 to 10 %, CO2 removed (v2.9),
  a lone tail miss forgiven (v3.3, which made NYISO and NEISO CALIBRATED), scoped exceptions (v3.10-3.19). Tighter: real-time tail (v2.7), coal shape (v2.8), NWPP price added (v3.16).
- **The label does not track CO2 skill.** PJM, SPP and MISO have 2-3 % CO2 error and read NOT-YET.
- **CO2 as "reported only" is wrong for a carbon model.** The stated reason (no 2025 eGRID, `calibration_verdict.py:153-161`) no longer holds, because 2025 fuel burn is on disk.

**Proposed rubric** (needs the owner's ruling, rule 37). Thresholds are my judgement unless an anchor is named.

| # | Metric | Pass | Why this level |
|---|---|---|---|
| 1 | CO2 level: the model's own plants x own rates vs fuel burned x EPA factor | Every year ±7 %, average miss ≤ 4 % | CEMS and fuel-based actuals already differ 1-6 % where CHP is small; EIA's 1-2-year CO2 *forecast* spread is 3.2-4.1 % ([table 2](https://www.eia.gov/outlooks/aeo/retrospective/pdf/table_2.pdf)) |
| 2 | CO2 skill: error in yearly change | Beats last year **and** the price rule | A model that loses to one line of arithmetic adds nothing |
| 3 | Fossil split: coal, combined cycle, other gas | Each within 3 points of fossil output | Current band, applied where the skill is |
| 4 | Mean price | ±10 % a year, ±5 % over all years | NYISO practice; Irish criterion |
| 5 | Price shape: monthly error and daily swing | ≤ 0.20 and 70-130 % of real | No anchor for the swing; it drives storage and solar value. Five of seven regions fail today |

Keep the checks on forced energy and tuning as separate pass/fail hygiene. Report tail hours and hourly r without scoring them.

## Corrections to the desk's two scripts

| Claim | Correct value | Reason |
|---|---|---|
| CO2 3.4 % vs 7.3 % for last year | 3.3 % vs 5.9 % | SPP 2019-20 actuals; one emission basis |
| Yearly change r = 0.93, sign 45/52 | r = 0.91, sign 50/52 | Same |
| Beats last year's split in 26 of 52 | 21 of 52 given the *actual* fossil total; **24 of 52** given the model's own; 33 of 52 with both on the actual total | `fair.py` hands the baseline an answer the model must produce, and uses five flat emission factors |
| Price 6.9 % vs 28.7 % for a gas regression | 6.9 % vs **19.7 %** (medians 6.1 vs 12.6) for delivered gas x a fitted heat rate, scored year left out | `skill.py` used Henry Hub only. The model still wins overall, but a gas regression wins in SPP (8.8 vs 10.5) and SOCO (6.4 vs 7.0) |

A plain merit-order stack (prior-year heat rates, no fitting, no must-run) scores 9.5 % on CO2 and misses coal share by 12 points; the model beats it in 44 of 52. The full model is worth far more than a naive stack.

## Published comparators

| Source | Result | Comparable? |
|---|---|---|
| Irish regulator's PLEXOS backcast 2020-23 ([SEM-25-010](https://www.semcommittee.com/files/semcommittee/2025-03/SEM-25-010%20SEM%20PLEXOS%20Model%20Validation%202024-2032%20Backcast%20Report.pdf)) | Mean price +0.1 % over the period; fuel mix "generally matched", no number | Price yes. Ours: 6.9 % per year; mean bias -0.6 % |
| PyPSA-Eur, Europe 2020-24 ([arXiv 2606.16486](https://arxiv.org/abs/2606.16486)) | Daily price error 20.8 % (SMAPE); too much coal, too little gas | Different metric |
| EIA outlook review ([table 1](https://www.eia.gov/outlooks/aeo/retrospective/pdf/table_1.pdf)) | Average miss: CO2 14.6 %, gas generation 19.8 %, coal generation 48.8 % | No: long-range forecasts, CO2 is economy-wide |
| NYISO GE MAPS benchmark | Zonal price -2 to -17 % (R: memo; PDF unreadable here) | Price only |

**I found no published annual CO2 backcast error for a US production-cost model**, so "as good as commercial models on carbon" can be neither claimed nor denied.

## The decisive test: forecast skill

Existing forecast-mode runs, CO2 error 2023/24/25 (R: `frontend/data/hindcast/*crossover*.json`): ERCOT -25/-23/+1, PJM -7/-10/-1, NEISO +13/+11/-2. Over these nine, 10.5 % vs 4.1 % for last year.
They predate the current keepers, so run it again, once, on a frozen configuration.

**Setup.** ERCOT, PJM, NEISO; 2020-2025; keeper configuration and offer bands frozen by commit SHA; no re-tuning after seeing results. 18 region-year solves for arm B.

| Input | Backcast | Arm B: known conditions | Arm C: true forecast | Why fair |
|---|---|---|---|---|
| Thermal outages, ERCOT day-ahead availability | Measured | Statistical rates from prior years | Same | Unknown in advance. This is uncertainty to quantify: 5 random draws in one year per region (15 more solves) |
| Nuclear, hydro | Actual | Planned refuelling and typical rate; normal water | Same | Only schedules are known |
| Heat and emission rates, operating floors, CHP floors | Same year | Pooled from prior years only | Same | Available beforehand |
| Coal delivery cap (ERCOT) | Same-year deliveries | Off, or prior-year stock | Same | Same-year deliveries nearly equal the answer |
| Fuel prices | Same-year delivered | Realised hub price + prior-year basis | Futures at the prior year-end | B isolates market response; C adds price risk |
| PJM neighbour price ladder | Same year | Prior-year ladder scaled by gas | Same | Same-year seams carry the answer |
| Fleet | Actual changes | Plants and dates filed by the prior year-end | Same | As known then |
| Demand, wind, solar | Actual | Actual | Prior-year forecast, normal weather | B is the policy question: given conditions, is the response right? |

**Baselines, using only arm B's inputs:** (a) last year's CO2; (b) last year's fossil total plus the change in demand less wind, solar, normal hydro and typical nuclear, split by last year's shares; (c) as (b) plus the price response fitted on earlier years only.

**Pass rule, fixed now, on arm B.** All four: (1) average CO2 error ≤ 5 % and no region above 7 %; (2) lower error than all three baselines on yearly CO2 change;
(3) right sign for every change larger than 3 %, slope 0.7-1.3; (4) coal share within 3 points on average in ERCOT and PJM.
If (2) holds but the paired 90 % interval includes zero, call it **inconclusive**, not a pass. If (1) or (2) fails, use the model for backcasts and scenario exploration only. Arm C is reported, not gated.

## Statement the owner can show an expert

> Across nine US regions in 2019-2025, given actual demand, weather, fuel prices and plant outages, the model reproduces annual power-sector CO2 to within 3.5 % on average (worst year 11.6 %) and
> average wholesale prices to within 7 %. It gets the direction of yearly CO2 change right in 50 of 52 cases. It clearly beats assuming no change from last year. On total CO2 it does not beat
> a simple rule based on last year's fuel split and the gas/coal price ratio, though it predicts the coal/gas split better than that rule, most clearly in PJM. These are in-sample results: the offer
> curves were tuned on the same years. Daily price swings are too flat in most regions, results for single plants are not reliable, and forecast accuracy has not been demonstrated.

## Not determined

- Which NWPP output belongs in the region: row 3 rests on EIA-923 and CEMS agreeing, not on a boundary check.
- Fuel-based CO2 is itself uncertain; CEMS reads 3-6 % lower in PJM and SPP and more where small or CHP plants matter. A 1-2 point difference between regions means little.
- The price rule's response (0.063-0.080 of coal share per unit log price ratio) is fitted on all regions with only the scored *year* left out. It uses later years, so it is slightly favoured.
