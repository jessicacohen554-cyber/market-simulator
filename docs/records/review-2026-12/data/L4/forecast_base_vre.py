"""L4: forecast-base wind/solar MW (constants.RENEWABLE_INSTALLED_MW) vs EIA-860 operable nameplate, end of 2025, by balancing
authority; plus what the model's own monthly table (_eia860_monthly_capacity) keeps after its silent zone-lookup drop."""
import sys; sys.path[:0]=["src","."]
import pandas as pd
from market_sim.config import paths
from market_sim.config.constants import RENEWABLE_INSTALLED_MW as R, RENEWABLE_AVG_CF as CF
from market_sim.config.iso_configs import get_iso_config
from market_sim.data.renewables import _eia860_monthly_capacity
from market_sim.data.fleet.eia860 import BA_CODE_TO_ISO
d = paths.EIA_860_DIR
g = pd.read_parquet(d/"eia860_generator_operable.parquet")
p = pd.read_parquet(d/"eia860_plant.parquet")[["Plant Code","Balancing Authority Code"]].drop_duplicates("Plant Code")
g = g.drop(columns=[c for c in g if c == "Balancing Authority Code"]).merge(p, on="Plant Code", how="left")
g = g[g.Status.astype(str).str.strip().str.upper() == "OP"]
g["iso"] = g["Balancing Authority Code"].map(BA_CODE_TO_ISO); g["mw"] = pd.to_numeric(g["Nameplate Capacity (MW)"], errors="coerce")
t = g.Technology.astype(str); g["f"] = None
g.loc[t.str.contains("Solar"), "f"] = "solar"; g.loc[t.str.contains("Onshore Wind"), "f"] = "wind"
m = g.groupby(["iso","f"]).mw.sum()
for iso, r in R.items():
    net = 0; ic = get_iso_config(iso); zn = list(getattr(ic, "zone_names", None) or [z if isinstance(z, str) else z.name for z in ic.zones])
    for f in ("wind","solar"):
        k = _eia860_monthly_capacity(iso, f, zn, None); k = 0 if k is None else k[:, -1].sum()
        a = m.get((iso, f), 0.0); e = (r[f]-a)*CF[iso][f]*8.76/1e3; net += e
        print(f"{iso:6s}{f:6s} forecast base {r[f]:7.0f}  EIA-860 by BA {a:7.0f}  gap {r[f]-a:8.0f} MW = {e:+6.1f} TWh/yr | kept by the model's zone lookup {k:7.0f} ({100*k/a-100 if a else 0:+.0f}%)")
    print(f"{iso:6s} net {net:+.1f} TWh/yr")
