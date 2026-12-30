"""L4: a FORECAST multiplies its wind/solar CF by the 2024 weather year's month-by-month commissioning ramp
(ScenarioConfig.vintage_capacity_ramp=True -> renewables._distribute_by_eia860). The fleet it is applied to is already fully
built, and the runner reuses the CF for every year to 2050, so the shortfall applies to every forecast year and every new MW."""
import sys, json, glob; sys.path[:0]=["src","."]
import dataclasses, numpy as np
from market_sim.config.scenarios import ScenarioConfig
from market_sim.config.iso_configs import get_iso_config
from market_sim.data.renewables import load_renewable_profiles
for iso in "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split():
    ic = get_iso_config(iso); d = getattr(ic, "default_scenario_overrides", None) or {}
    c = ScenarioConfig(iso=iso, mode="forecast"); c = dataclasses.replace(c, **{k: v for k, v in d.items() if hasattr(c, k)})
    out = {}
    try: load_renewable_profiles(iso, 2024, ic, c)
    except ValueError as e: print(f"{iso:6s} forecast renewables cannot load: {e}"); continue
    for on in (True, False):
        w, wc, s, sc = load_renewable_profiles(iso, 2024, ic, dataclasses.replace(c, vintage_capacity_ramp=on))
        out[on] = ((w*wc[:,None]).sum()/1e6, (s*sc[:,None]).sum()/1e6, (s*sc[:,None]).sum(0)[:744].sum()/1e6)
    f = sorted(glob.glob(f"results/scn-campaign-policy-2026-09-06/{iso}/*/full_horizon_summary.json"))
    g = json.load(open(f[0]))["trajectory"][0]["generation_by_fuel_mwh"] if f else {}
    (w1, s1, j1), (w0, s0, j0) = out[True], out[False]
    print(f"{iso:6s} wind {w1:6.1f} vs {w0:6.1f} TWh ({100*(w1/w0-1) if w0 else 0:+5.1f}%)  solar {s1:5.1f} vs {s0:5.1f} ({100*(s1/s0-1):+5.1f}%; January {100*(j1/j0-1):+5.1f}%)  lost {w0+s0-w1-s1:5.1f} TWh"
          f"  | stored 2026 run: wind {g.get('wind',0)/1e6:.1f} solar {g.get('solar',0)/1e6:.1f}")
