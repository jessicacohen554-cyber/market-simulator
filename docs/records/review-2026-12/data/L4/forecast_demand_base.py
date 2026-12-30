"""L4: forecast demand level = weather-year 2024 load x near growth compounded from 2024, against measured 2025
(same EIA-930 reference) and the publisher's own forecast for the same year."""
import sys, json; sys.path[:0]=["src","."]
from market_sim.config.constants import DEMAND_GROWTH_RATES as G
r = json.load(open("data/raw/_validation-source/calibration_reference.json"))["isos"]
def twh(d):
    d = d["demand"]; return d if isinstance(d,(int,float)) else next(v for k,v in d.items() if "twh" in k.lower() and isinstance(v,(int,float)))
for iso in G:
    if iso not in r or "2025" not in r[iso]: continue
    a, b, g = twh(r[iso]["2024"]), twh(r[iso]["2025"]), G[iso]["mid"]["near"]
    print(f"{iso:6s} 2024 {a:6.1f}  2025 measured {b:6.1f} ({100*(b/a-1):+.1f}%)  model 2025 {a*(1+g):6.1f}  model 2026 {a*(1+g)**2:6.1f}  if based on 2025: {b*(1+g):6.1f}  excess {a*(1+g)**2-b*(1+g):+5.1f} TWh ({100*(a*(1+g)/b-1):+.1f}%)")
