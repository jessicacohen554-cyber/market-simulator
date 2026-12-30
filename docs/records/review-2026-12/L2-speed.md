# L2: how to solve a year faster without losing accuracy

2026-12-30. Labels: **measured** (I ran it on this box), **read** (a repo record or web page says so), **inferred**.
Scripts and raw output: `data/L2/` (`results.txt` has the main runs). No full-year LP was run and nothing in `src/` changed.

## Result

**Yes, the year can be split, provided the split is only used to find a starting point.** Solve the months in parallel,
join their solutions, then let one full-horizon LP finish from there. The answer is still the optimum of the same
8760 h LP with every plant block, and prices are still its own duals.

1. **Measured, January to March 2023, solver CPU time.** Eight of nine ISOs reach the same optimum in 36-53% of today's
   P0 time, if each month has its own core. At six months (four ISOs) it is 19-27%. NWPP gets slower (220%).
2. **Do not use the split alone.** Months solved separately and joined give CO2 errors up to 0.7% (ERCOT) and price
   errors up to $0.68/MWh (CAISO). The finishing solve removes them.
3. **Front-end conditionals work, with a check.** Dropping unit-hours priced more than $50/MWh away from the margin halves
   the finishing LP. Every dropped column is then re-priced and put back if it was wrong, so nothing is approximated.
4. **One small leak remains.** Another equally optimal P0 slightly changes P1's bids. End to end, P1 load-weighted price moves
   by at most $0.003/MWh and CO2 by at most 0.011% (four ISOs).
5. **Full-year expectation: about 2-3x less LP time on 4 cores (inferred).** The largest risk is that the finishing solve
   grows faster than the horizon.

## Ranked ideas

| # | Idea | Expected gain | Evidence | Accuracy risk | Effort |
|---|---|---|---|---|---|
| 1 | Month blocks in parallel, then a near-margin full-horizon finish, for P0 | P0 about 2-3x on 4 cores | measured to 4344 h; full year inferred | Same optimum; ties can move | 1-2 weeks (inferred) |
| 2 | Start P1 from this year's P0 basis (`MARKET_SIM_P1_BASIS_SEED`, already in the code) | ERCOT P1 287 to 139 s, year -19% (read) | read; 3.3x at 2184 h ERCOT, 3.2x NYISO, 5.7x CAISO (measured) | Same optimum; ties can move | None, but **needs the owner's ruling** |
| 3 | Near-margin columns in P1, on top of 2 | ERCOT 6.4 to 5.7 s; NYISO none; CAISO worse (9.9 to 41.6 s) | measured | None after the re-price check | Days; per ISO |
| 4 | Months only, no full-horizon LP, repeated rounds | Similar time, less memory | measured | **Not exact**: CAISO $0.74/MWh, NWPP and some blocks infeasible | Do not use for keepers |
| 5 | Commercial solver (Gurobi, COPT, Xpress) | Unknown: no energy-LP ratio against HiGHS found | not tested | Low | Licence, and CLAUDE.md allows only HiGHS |
| 6 | GPU first-order solver (cuOpt, HiPDLP) | Unknown | not tested | Approximate optimum, so approximate duals | GPU box |
| 7 | HiPO interior point | None at 1 thread | measured: NEISO unfinished at 50 s, simplex 8.7 s | Needs crossover for exact duals | Multi-thread untested |
| 8 | Upgrade HiGHS 1.14.0 to 1.16.1 | None for simplex | measured: same 42,766 iterations and time | None | Low |
| 9 | Rust | About none | HiGHS (C++) is already 80-96% of a year (read). A battery model is far smaller, so no guide here | None | High |

Idea 2 is the owner's call because the 2026-09-19 ruling (miso-262) turned the seed off after replays diverged
(`scripts/run_calibration.py:8800`). The large divergences there (4-24 TWh) were in later years of multi-year runs that also
used cross-year state. First years moved 0.005 and 0.144 TWh. Idea 1 is the same class of change, so it needs the same ruling.

## Prototype: P0, today against the split

CPU seconds inside HiGHS, 1 thread, 48 h overlap, $50 margin. "Split" = slowest month + finish, one core per month, without LP build, load, stitching and slicing (up to about 1.5 s here).

| ISO | Hours | Rows x columns | Today | Slowest month + finish | Split / today | Months joined, no finish: price MAE, CO2 |
|---|---|---|---|---|---|---|
| ERCOT | 2184 | 73k x 5.6M | 21.3 | 5.6 + 5.7 | 53% | $0.094, -0.69% |
| CAISO | 2184 | 52k x 4.1M | 46.1 | 14.7 + 8.8 | 51% | $0.68, -0.005% |
| PJM (a) | 2184 | 595k x 6.6M | 34.4 | 9.3 + 5.0 | 42% | $0.004, +0.017% |
| MISO | 2184 | 124k x 7.8M | 32.0 | 8.8 + 4.1 | 40% | $0.003, -0.008% |
| NYISO | 2160 | 220k x 2.4M | 23.9 | 6.8 + 2.3 | 38% | $0.022, +0.13% |
| NWPP | 2160 | 45k x 1.8M | 38.5 | 11.4 + **73.5** | **220%** | $0.25, -0.03% |
| NYISO | 4344 | 441k x 4.9M | 51.9 | 7.1 + 6.5 | 26% | $0.023, +0.06% |
| NEISO | 4344 | 111k x 3.8M | 21.8 | 2.5 + 3.3 | 27% | $0.041, -0.27% |
| SPP | 4344 | 22k x 5.6M | 22.7 | 2.0 + 2.2 | 19% | $0.0005, +0.0003% |
| SOCO | 4344 | 96k x 2.1M | 24.4 | 2.1 + 4.1 | 25% | $0.126, -0.29% |

(a) Without DA virtual bids: that licensed corpus is absent here, so this is not PJM's keeper recipe.
NEISO, SPP and SOCO were also run at 2184 h, with a full-column finish: 36%, 51% and 47% of today.

**After the finish, on the same LP (measured, all nine):** objective equal to 1e-14 relative, CO2 to 1e-6, load-weighted price equal
where I measured it (SOCO, NWPP). Up to 9% of generation (NWPP), 1.7% (CAISO) and under 1% elsewhere swaps between
equal-cost units or hours. Unweighted prices match except in CAISO, NWPP and a few NYISO hours, where the optimum has more
than one valid price. In CAISO P1 all of that sits in the import zones that carry no load: load-weighted change 0.0000.

**P0 then P1 end to end (measured, $50 margin, P1 rebuilt from the split P0):**

| ISO | P1 bids changed | Load-weighted price MAE | CO2 |
|---|---|---|---|
| ERCOT | 0.13% of columns, max $0.20 | $0.0016 | +0.005% |
| MISO | 0.13%, max $1.17 | $0.0001 | +0.00001% |
| NYISO | 0.37%, max $3.33 | $0.0019 | -0.011% |
| CAISO | 0.09%, max $0.31 | $0.0010 | +0.0009% |

A full-column finish changed no bids in NYISO or CAISO, but 744 in ERCOT ($0.0028). This is tie noise the model already has.

**Scaling.** Today's solve grows as hours^1.2-1.4 (measured, seven ISOs), so months are cheaper even run one after another.
The NYISO finish grew 2.8x for 2x the hours, against 2.2x for today's solve. Two blocks at once gave 1.48x, not 2x
(MISO, 32.7 to 22.1 s wall), so memory bandwidth limits the gain. The seed's ERCOT gain also shrinks from 3.3x here to 2.06x at full year (read).

**Cut at month ends.** Half-month cuts split monthly budgets and made the NEISO finish far worse (11,397 iterations against 106; an early run, not in `results.txt`).
A 168 h overlap was no better than 48 h.

## What couples hours, and which keepers arm it

From the LP inputs themselves (2023, `census.py`), checked against `run_config.json`. All nine have storage with a cyclic year
end and monthly hydro budgets. The error column is for months alone; the finish removes it.

| Coupling | Armed in | Treatment in a block | Error without the finish |
|---|---|---|---|
| Storage SOC, cyclic end | all nine | Block cyclic over its window | Small, except CAISO (up to 1,447 h storage) |
| Daily SOC pin | ERCOT | Pinned within the block; level may differ between blocks | Not isolated; nearly all these rows bind (431 of 440 long storage rows) |
| Monthly hydro budget | all nine | Exact when cut at month ends | None |
| 3-day and weekly hydro budgets | NYISO | Pro rata where one straddles a cut | Small |
| Oil monthly budget | NEISO | Exact at month ends | None |
| Coal piles, cumulative by month | ERCOT, SOCO, NWPP | Pro rata; price-coordination untested | Not isolated; these three ISOs have large errors |
| Annual coal budget | MISO (62 yards), NEISO (1) | Pro rata | Small in the winter quarter |
| Ramps | PJM (1,399 units), NYISO (305) | Freed at the edge; overlap covers it | Negligible |
| Hydro cascade, pondage | NWPP; SOCO | Window-cyclic | NWPP is the case that fails |
| Reserves, interfaces, import bands | several | Exact, within the hour or month | None |
| RPS, mass caps, posture, unit commitment | **none of the nine** | Annual rows would need a price or a budget from P0 | Untested; matters for forecasts |

I checked the LP inputs for 2023 only; how often rows bind may differ in other years.

## The other questions

- **Is P0 avoidable?** Not today: P1 needs its monthly run lengths (`model/commitment.py:210`) and commitment floors. It need
  not be a second cold solve, though, and ideas 1 and 2 remove most of that cost. Using joined months directly as P0 is untested.
- **Conditionals.** About 11% of ERCOT generation columns are already fixed, and removing those did not cut simplex time (read,
  `PRECOMMIT-perfc-orchestration-2026-09-20.md`). Price-based dropping cuts time per iteration, not iterations: ERCOT cold P1 went
  21.4 to 8.5 s at $20. At $5, unchecked, prices were wrong by $380/MWh. The re-price check is essential.
- **Presolve stays off.** The 3.9x penalty stands, but `FINDING-perfc-s3-presolve-2026-09-20.md:333` blames the wrong step: its
  own log (lines 222-235) shows the dependent-equations search took under 2 s, not 1000 s.
- **Memory (measured, 2184 h).** Block processes peaked at 0.4-3.0 GB, including inherited parent memory. Halving ERCOT's columns
  cut HiGHS from 1.45 to 0.83 GB. Full-year peak is unmeasured; today's is 12.8-13.3 GB for ERCOT, MISO and PJM (read).
- **Solver facts (read).** HiGHS's [solver page](https://ergo-code.github.io/HiGHS/dev/solvers/) says PDLP on CPU is unlikely to
  compete, and the same of its parallel simplex. HiPO with crossover arrived by
  [v1.16.1](https://github.com/ERGO-Code/HiGHS/releases). NVIDIA's [barrier results](https://developer.nvidia.com/blog/solve-linear-programs-using-the-gpu-accelerated-barrier-method-in-nvidia-cuopt/)
  are vendor claims, run without crossover. Splitting a year with overlap is established practice
  ([NREL 2014](https://www.osti.gov/scitech/biblio/1123223-time-domain-partitioning-electricity-production-cost-simulations); abstract only, full text blocked here).

## Full-year test (not run)

**Before it:** owner's ruling on warm starts, and a PRECOMMIT that allows a same-box timing control (rule 29 normally bars one).
**Where:** one shard per ISO (rule 32), at least 4 cores and 16 GB, nothing else running. NEISO 2023 first as a smoke test (135 s today),
then **ERCOT 2025** (recorded: P0 335 s, P1 364 s, year 786 s, peak 12.8 GB), then PJM 2023 and CAISO 2024.

- **Arm A, today:** the keeper recipe, cold P0 and P1, 1 thread, presolve off, both basis seeds 0. Save each LP, solution and basis.
- **Arm B, split:** 12 calendar-month blocks, 48 h overlap each side, 4 processes, 1 thread each. Join. Finish P0 on columns within
  $50 of the margin; re-price all columns; add any wrong-signed by more than 1e-7; repeat until none. Build P1 from that P0, solve it from
  the P0 basis (column dropping in P1 for ERCOT only).
- **Arm C, same-LP check:** solve arm A's exact P1 with arm B's P1 method.

| Check | Pass |
|---|---|
| Each LP: relative objective difference and duality gap | <= 1e-9 |
| Each LP: largest bound or row violation; dropped columns still wrong-signed | <= 1e-6; zero |
| Arm C against A: load-weighted price MAE; annual CO2 | <= $0.001/MWh; <= 1e-5 relative |
| Arm B against A: load-weighted price MAE; annual CO2 | <= $0.02/MWh; <= 0.05% |
| Arm B against A: any class's annual energy; calibration verdict | <= 0.1 TWh; every gate unchanged |
| P0 + P1 wall time, including build, join and slicing | <= 50% of arm A |
| Peak memory of all processes together | <= 14 GB |

**Stop and fall back to today's solve** if a block is infeasible or the P0 finish passes 50% of arm A's P0 time. NWPP stays on today's
route. If accuracy passes but speed fails, keep idea 2 alone.

## Limits

January to March 2023, or to June for four ISOs. P1 was tested in four ISOs. Times vary by about 10% on this shared box.
Summer scarcity is untested and could lengthen the finish.
