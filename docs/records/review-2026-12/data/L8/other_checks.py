"""L8 step 8: (a) hourly naive check, (b) diurnal amplitude, (c) forecast-mode crossover vs persistence, (d) hindcast CO2 on a footprint-exact actual, (e) C1 vs CO2 volume basis."""
import glob, gzip, json, re, sys
import numpy as np, pandas as pd
S = sys.argv[1]; D = pd.read_parquet(f"{S}/co2_scores.parquet").set_index(["iso", "year"]); D["grid"] = D.act1 - D.btm
print("(a) r of actual hourly gas / coal with measured demand - wind - solar - nuclear - hydro (EIA-930), 2023-2025 pooled by year")
for i, b in dict(ERCOT="ERCO", PJM="PJM", MISO="MISO", SPP="SWPP", NEISO="ISNE", NYISO="NYIS", SOCO="SOCO", CAISO="CISO").items():
    try:
        f = pd.read_parquet(f"data/raw/{b}_fueltype.parquet").pivot_table(index="period", columns="fueltype", values="value_mwh"); r = pd.read_parquet(f"data/raw/{b}_region.parquet"); d = r[r.type == "D"].set_index("period").value_mwh
        x = f.join(d.rename("D")); x = x[(x.D > 0)]; res = x.D - sum(x[c].fillna(0) for c in ("WND", "SUN", "NUC", "WAT") if c in x)
        yr = x.index.year; print(i, {int(y): tuple(round(float(np.corrcoef(*x[yr == y].assign(res=res[yr == y])[[c, "res"]].dropna().T.to_numpy())[0, 1]), 3) for c in ("NG", "COL") if c in x and x[c].mean() > 600) for y in (2023, 2024, 2025) if (yr == y).sum() > 7000})
    except Exception as e: print(i, "skip", repr(e)[:80])
print("(b) hour-of-day price amplitude, model as % of measured (reported-only)")
for i in "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split():
    k = json.loads(re.search(r'statusParts\["%s"\]=(.*?);?\s*$' % i, open(f"frontend/data/backcast/status/{i}.js").read(), re.S).group(1).rstrip().rstrip(";"))["keeper"]
    a = [(r["year"], round(100 * r["model"] / r["actual"])) for r in k["reported"].get("diurnal_amplitude", {}).get("records", []) if r.get("actual")]; print(i, a, "mean", np.mean([v for _, v in a]).round() if a else None)
print("(c) forecast-mode crossover, class-volume CO2 error % vs persistence")
r = []
for f in ("ercot-2023-2027-crossover-ffr2a", "pjm-2023-2027-crossover-ffr2a", "miso-2023-2027-crossover-ffr2a", "neiso-2023-2027-crossover-capxd14", "nyiso-2023-2027-crossover-capxd10"):
    j = json.load(open(f"frontend/data/hindcast/{f}.json"))["score"]["dispatch_skill"]["metrics"]; i = f.split("-")[0].upper()
    if i == "ERCOT": print(list(j))
    for y in ("2023", "2024", "2025"):
        a = D.act1; pm = [v.get(y, {}).get("forecast_signed") for k, v in j.items() if "price" in k or "lmp" in k][:1]
        r.append((i, int(y), 100 * j["co2"][y]["forecast_signed"], 100 * (a[i, int(y) - 1] / a[i, int(y)] - 1), 100 * (a[i, 2022] / a[i, int(y)] - 1), 100 * (D.mod1 / D.act1 - 1)[i, int(y)], 100 * pm[0] if pm and pm[0] is not None else np.nan))
X = pd.DataFrame(r, columns="iso year fcst_mode last_year y2022_held backcast price".split()); print(X.round(1).to_string()); print(X.iloc[:, 2:].abs().mean().round(1).to_dict())
print("(d) hindcast (latest registered per ISO)")
for f in sorted(glob.glob("frontend/data/hindcast/*-2021-2025-realized*.json")):
    j = json.load(open(f))["score"].get("co2", {}); i = f.split("/")[-1].split("-")[0].upper()
    if j.get("model") and i in D.index.get_level_values(0): print(f.split("/")[-1][:-5], {y: (round(float(v) / 1e6, 1), "pub", round(100 * (float(v) / float(j["actual"][y]) - 1)) if y in j["actual"] else None, "grid-basis", round(100 * (float(v) / 1e6 / D.grid[i, int(y)] - 1)), "cems", round(100 * (float(v) / 1e6 / D.cems[i, int(y)] - 1))) for y, v in j["model"].items()})
print("(e) NWPP/CAISO/MISO/SPP: fossil grid TWh, C1 classFull vs CO2 volume basis")
for i in ("NWPP", "CAISO", "MISO", "SPP"):
    print(i, {y: (round(sum(v for k, v in json.load(gzip.open(f"frontend/data/backcast/bench/{i}/{y}.json.gz"))["bench"]["classFull"].items() if k[:3] in ("COA", "CC_", "CT_", "ST_", "OTHER_FOSSIL"[:3]) and k != "OTHER"), 1), round(D.gridAct[i, y], 1), round(D.modMWh[i, y], 1)) for y in range(2019, 2026)})
