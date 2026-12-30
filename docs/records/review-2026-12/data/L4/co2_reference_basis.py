"""L4: rebuild the hindcast scorer's CO2 'actual' on three bases (Mt, metric).
state  = scripts/score_capacity_hindcast.py state sum;  ba = CAMPD filtered to the EIA-860 BA;
cov    = CEMS fossil share of the BA's eGRID 2023 CO2 (non-CEMS plants the model does dispatch)."""
import sys, pathlib, pandas as pd
sys.path[:0] = ["src", "."]
import scripts.score_capacity_hindcast as s
base = pathlib.Path("data/raw/campd-unit-level")
for iso in ["ERCOT", "PJM", "CAISO", "NYISO", "MISO", "NEISO", "SPP"]:
    codes, states = s._iso_plant_codes_and_states(iso)
    use = sorted(set(states) | set(s.ISO_CAMPD_STATES.get(iso, [])))
    for y in (2023, 2024, 2025):
        st = ba = n = nn = 0.0
        miss = []
        for z in use:
            p = base / f"{z}_{y}.parquet"
            if not p.exists():
                miss.append(z); continue
            d = pd.read_parquet(p, columns=["facilityId", "co2Mass", "grossLoad"])
            m = pd.to_numeric(d.facilityId, errors="coerce").isin(codes)
            c = pd.to_numeric(d.co2Mass, errors="coerce")
            if z in s.ISO_CAMPD_STATES.get(iso, []): st += c.sum()
            ba += c[m].sum()
            g = d.grossLoad.fillna(0); nn += g[m & c.isna()].sum(); n += g[m].sum()
        k = s.SHORT_TON_TO_METRIC / 1e6
        print(f"{iso} {y} state={st*k:6.1f} ba={ba*k:6.1f} grossTWh={n/1e6:6.1f} of which CO2 missing={nn/1e6:5.2f} no file={miss}")
