"""L8 step 7: price baselines, amplitude, and what a measured residual load alone scores on the C4 hourly test."""
import glob, json, re, sys, gzip
import numpy as np, pandas as pd
S = sys.argv[1]; ISOS = "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split()
F = pd.read_parquet(f"{S}/footprint.parquet"); P = pd.read_parquet("data/raw/_processed-legacy/eia923_monthly_fuel_costs.parquet"); P = P[(P.fuel_group == "Natural Gas") & P.price_per_mmbtu.between(.3, 60)]
P["w"] = P.price_per_mmbtu * P.quantity; g = P.merge(F, on=["year", "plant_id"]).groupby(["iso", "year"])[["w", "quantity"]].sum(); gas = g.w / g.quantity
R, AM, TL, HC = [], [], [], []
for i in ISOS:
    k = json.loads(re.search(r'statusParts\["%s"\]=(.*?);?\s*$' % i, open(f"frontend/data/backcast/status/{i}.js").read(), re.S).group(1).rstrip().rstrip(";"))["keeper"]
    p = {r["year"]: (r["model"], r["actual"]) for r in k["criteria"]["price_mean"]["records"] if r["key"] is None and r.get("actual")}
    for y, (m, a) in p.items():
        o = [z for z in p if z != y]
        if len(o) < 2: continue
        X = np.array([[1, gas[i, z]] for z in o]); b = np.linalg.lstsq(X, np.array([p[z][1] for z in o]), rcond=None)[0]; kk = np.median([p[z][1] / gas[i, z] for z in o])
        R.append(dict(iso=i, year=y, model=100 * (m / a - 1), loo_ols=100 * ((b @ [1, gas[i, y]]) / a - 1), loo_heatrate=100 * (kk * gas[i, y] / a - 1), last_heatrate=100 * (p[y - 1][1] / gas[i, y - 1] * gas[i, y] / a - 1) if y - 1 in p else np.nan))
    for r in k["reported"].get("diurnal_amplitude", {}).get("records", []): AM.append((i, r["year"], r.get("model"), r.get("actual"), str(r.get("magnitude"))[:60]))
    for r in k["criteria"]["price_tail"]["records"]: TL.append((i, r["year"], r.get("key"), r.get("model"), r.get("actual"), r["status"]))
    for r in k["criteria"]["dispatch_corr"]["records"]: HC.append((i, r["year"], r.get("key"), str(r.get("magnitude"))[:60], r["status"]))
R = pd.DataFrame(R); A = R.copy(); A.iloc[:, 2:] = A.iloc[:, 2:].abs(); print(A.drop(columns="year").groupby("iso").mean().round(1)); print("n", len(A), A.iloc[:, 2:].agg(["mean", "median"]).round(1)); Q = A[~((A.iso == "ERCOT") & (A.year == 2021))].dropna(); print("ex Uri, paired", len(Q), Q.iloc[:, 2:].agg(["mean", "median"]).round(1), "bias", R.model.mean().round(1))
R.round(1).to_csv("docs/records/review-2026-12/data/L8/price_baselines.csv", index=False)
print(AM[:3]); T = pd.DataFrame(TL, columns="iso y key m a st".split()); print(T[T.a.notna()].to_string()); print(pd.DataFrame(HC, columns="iso y k mag st".split()).pivot_table(index=["iso", "k"], columns="y", values="mag", aggfunc="first").to_string())
