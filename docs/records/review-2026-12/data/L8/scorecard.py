"""L8 step 9: scorecard by ISO with uncertainty (bootstrap over years within an ISO), from the CSVs beside this file."""
import sys
import numpy as np, pandas as pd
H = "docs/records/review-2026-12/data/L8/"; S = sys.argv[1]; rng = np.random.default_rng(1)
D = pd.read_parquet(f"{S}/co2_scores.parquet"); B = pd.read_csv(H + "baselines.csv"); P = pd.read_csv(H + "price_baselines.csv")
D["e1"], D["e2"], D["e3"] = (100 * (D[c] / D.act1 - 1) for c in ("mod1", "mod2", "mod3")); D["vol"] = 100 * (D.modMWh / D.gridAct - 1)
def ci(x): x = np.asarray(x, float); return "%.1f..%.1f" % tuple(np.percentile(x[rng.integers(0, len(x), (4000, len(x)))].mean(1), [5, 95]))
r = []
for i in "ERCOT PJM MISO NYISO NEISO SPP CAISO SOCO NWPP".split():
    d, b, p = D[D.iso == i], B[B.iso == i], P[P.iso == i]; m, l = b.model.abs(), b.persist.abs()
    r.append(dict(iso=i, n=len(d), mae=round(d.e1.abs().mean(), 1), ci90=ci(d.e1.abs()), bias=round(d.e1.mean(), 1), worst=round(d.e1[d.e1.abs().idxmax()], 1), plant_prior=round(d.e3.abs().mean(), 1), n_b=len(b), m_b=round(m.mean(), 1), last=round(l.mean(), 1), diff90=ci(m - l),
                  split=round(b.split_act.abs().mean(), 1), price=round(b.price_act.abs().mean(), 1), price_mod=round(b.price_mod.abs().mean(), 1), norm=round(b.model_split.abs().mean(), 1), win_last=int((m < l).sum()), win_price=int((m < b.price_mod.abs()).sum()), lmp=round(p.model.abs().mean(), 1), lmp90=ci(p.model.abs()), lmp_heat=round(p.loo_heatrate.abs().mean(), 1)))
print(pd.DataFrame(r).to_string()); print(D.pivot(index="iso", columns="year", values="e2").round(1).to_string())
print("all n", len(D), "MAE", D.e1.abs().mean().round(2), "within 5%", (D.e1.abs() <= 5).sum(), "within 7%", (D.e1.abs() <= 7).sum(), "negative", (D.e1 < 0).sum())
t = D[D.year >= 2021].groupby("year")[["mod1", "act1"]].sum(); print("nine regions summed", (100 * (t["mod1"] / t.act1 - 1)).round(1).to_dict())
for y0, y1 in ((2019, 2021), (2022, 2025)): print(y0, y1, D[D.year.between(y0, y1)].e1.abs().mean().round(2))
