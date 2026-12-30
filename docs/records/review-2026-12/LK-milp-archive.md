# LK: the MILP unit-commitment stage is archived (2026-12-30)

**Ruling D5 (owner):** *"Don't remove MILP code just archive the MILP."* This replaces D4.

- The code stays where it is, switched off (`unit_commitment_milp = False`), like the archived P2 pass. No region or keeper uses it.
- Do not develop, re-test or propose it without a new owner ruling.
- A full removal was built and tested, then reverted (commits `eb8821da`, `23a8f72d`, `2d36c140`). No code outside this folder differs
  from before it, apart from the "archived" labels.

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
