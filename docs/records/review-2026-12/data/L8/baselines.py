"""L8 step 6: baselines on the corrected CO2 benchmark. argv[1] = scratch dir. Fuel prices: EIA-923 delivered cost, footprint plants. All use one set of class CO2 factors (I1).
 persist      last year's actual CO2
 split_act    last year's class split x this year's ACTUAL fossil MWh (the desk's baseline; is handed the actual total)
 split_mod    last year's class split x the MODEL's fossil MWh (same total as the model: isolates the dispatch split)
 price_mod    split_mod with the coal share moved by b*dln(gas/coal price); b fitted leaving the scored year out
 stack_mod    copper-plate merit order on the model's hourly fossil load: prior-year plant heat rates, annual fuel
              prices, flat textbook availability, no network, no outages data, no offer curves, nothing fitted"""
import glob, json, re, sys
import numpy as np, pandas as pd
S = sys.argv[1]; ISOS = "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split(); rng = np.random.default_rng(0)
C = pd.read_parquet(f"{S}/class.parquet"); C["I1"] = C.I1.fillna(C.I0); C["coal"] = C.klass.str.startswith("COAL")
F = pd.read_parquet(f"{S}/footprint.parquet")
P = pd.read_parquet("data/raw/_processed-legacy/eia923_monthly_fuel_costs.parquet"); P = P[P.price_per_mmbtu.between(.3, 60)]
P["w"] = P.price_per_mmbtu * P.quantity
st = P.merge(F.rename(columns={"plant_id": "plant_id"}), on=["year", "plant_id"])
def wavg(d, keys): g = d.groupby(keys)[["w", "quantity"]].sum(); return g.w / g.quantity
price = wavg(st, ["iso", "year", "fuel_group"]).unstack(); price = price.rename(columns=lambda c: {"Coal": "coal", "Natural Gas": "gas"}.get(c, c))
natcoal = wavg(P[P.fuel_group == "Coal"], ["year"]); price["coal"] = [c if c == c else natcoal[k[1]] for k, c in price.coal.items()]
price["lr"] = np.log(price.gas / price.coal); print(price[["gas", "coal"]].unstack().round(2).to_string())
V = {k: d.set_index("klass") for k, d in C.groupby(["iso", "year"])}
co2 = lambda v, d: float((v.reindex(d.index).fillna(0) * d.I1).sum())
sh = {k: d.act[d.coal].sum() / d.act.sum() for k, d in V.items()}
chg = pd.DataFrame([(i, y, sh[i, y] - sh[i, y - 1], price.lr[i, y] - price.lr[i, y - 1]) for i, y in V if (i, y - 1) in V and sh[i, y] > .05], columns="iso year ds dl".split())
# simple stack
caps = pd.read_parquet(f"{S}/caps.parquet"); caps["plant_code"] = caps.plant_code.astype("int64")
E = pd.read_csv("data/raw/eia-923-generation-fuel/eia923_generation_fuel_2019_2025.csv"); 
for k in ["plant_id", "elec_fuel_mmbtu", "net_generation_mwh"]: E[k] = pd.to_numeric(E[k], errors="coerce")
E["fam"] = np.where(E.fuel_type.isin(["BIT", "SUB", "LIG", "RC", "WC", "PC", "ANT"]), "coal", np.where(E.fuel_type == "NG", "gas", "x"))
E["pmg"] = np.where(E.prime_mover.isin(["CA", "CT", "CS", "CC"]), "CC", np.where(E.prime_mover.isin(["GT", "IC"]), "CT", "ST"))
hr = E[E.fam != "x"].groupby(["year", "plant_id", "fam", "pmg"])[["elec_fuel_mmbtu", "net_generation_mwh"]].sum(); hr = (hr.elec_fuel_mmbtu / hr.net_generation_mwh.where(hr.net_generation_mwh > 2000)); hr = hr[(hr > 5) & (hr < 20)]
PM = dict(coal=("coal", "ST"), gas_cc=("gas", "CC"), gas_ct=("gas", "CT"), gas_st=("gas", "ST")); DEF = dict(coal=10.4, gas_cc=7.3, gas_ct=11.3, gas_st=11.0)
AV = dict(coal=.80, gas_cc=.87, gas_ct=.90, gas_st=.80); VOM = dict(coal=4.5, gas_cc=2.5, gas_ct=5., gas_st=5.)
pc = wavg(P[P.fuel_group == "Coal"], ["year", "plant_id"])
B = {i: next(b for b in glob.glob("results/calibration/*") if i.lower() in b) for i in ISOS}
def stack(i, y):
    u = caps[(caps.iso == i) & (caps.year == y)].groupby(["plant_code", "plant_group", "fuel"], as_index=False).cap_mw_max.sum()
    yy = max(y - 1, 2019); hrs = [hr.get((yy, p, *PM[f]), np.nan) for p, f in zip(u.plant_code, u.fuel)]
    u["hr"] = hrs; u["hr"] = u.hr.fillna(u.fuel.map(DEF))
    fp = [pc.get((y, p), price.coal[i, y]) if f == "coal" else price.gas[i, y] for p, f in zip(u.plant_code, u.fuel)]
    u["mc"] = u.hr * np.array(fp, float) + u.fuel.map(VOM); u = u.sort_values("mc"); cap = (u.cap_mw_max * u.fuel.map(AV)).to_numpy(float)
    h = pd.read_parquet(f"{B[i]}/hourly/class_hourly_{y}.parquet"); h = h[h.klass.astype(str).str.match(r"COAL|CC_|CT_|ST_")]; L = h.groupby("hour").mw.sum().to_numpy(float)
    top = np.cumsum(cap); gen = np.clip(L[:, None] - (top - cap)[None, :], 0, cap[None, :]).sum(0) / 1e6
    return pd.Series(gen, index=u.plant_group.to_numpy()).groupby(level=0).sum()
R = []
for (i, y), d in V.items():
    if (i, y - 1) not in V: continue
    p = V[i, y - 1]; A = co2(d.act, d); T, M = d.act.sum(), d["mod"].sum(); s0 = p.act / p.act.sum()
    q = chg[chg.year != y]; b = float((q.ds * q.dl).sum() / (q.dl ** 2).sum())
    s1 = s0.copy(); c0 = s0[p.coal].sum(); ds = b * (price.lr[i, y] - price.lr[i, y - 1]) if c0 > .05 else 0
    if ds: s1[p.coal] *= (c0 + ds) / c0; s1[~p.coal] *= (1 - c0 - ds) / (1 - c0)
    k = stack(i, y).add(d.btm, fill_value=0)
    R.append(dict(iso=i, year=y, model=co2(d["mod"], d), persist=co2(p.act, p), split_act=co2(s0 * T, d), split_mod=co2(s0 * M, d), price_act=co2(s1 * T, d), price_mod=co2(s1 * M, d), stack_mod=co2(k, d), act=A, prev=co2(p.act, p), mprev=co2(p["mod"], p),
                  model_split=co2(d["mod"] / M * T, d), b=b, csh_model=100 * (d["mod"][d.coal].sum() / M - sh[i, y]), csh_last=100 * (c0 - sh[i, y]), csh_price=100 * (c0 + ds - sh[i, y]), csh_stack=100 * (k[k.index.str.startswith("COAL")].sum() / k.sum() - sh[i, y])))
R = pd.DataFrame(R); cols = "model model_split persist split_act price_act split_mod price_mod stack_mod".split()
X = R[["iso", "year"]].copy()
for c in cols: X[c] = 100 * (R[c] / R.act - 1)
X.round(2).to_csv("docs/records/review-2026-12/data/L8/baselines.csv", index=False)
Z = X.copy(); Z[cols] = Z[cols].abs(); print("b", R.b.min().round(3), R.b.max().round(3))
print("CO2 MAE %, by ISO\n", Z.groupby("iso")[cols].mean().round(1).to_string()); print(Z[cols].agg(["mean", "median"]).round(2).to_string())
print("by year\n", Z.groupby("year")[cols].mean().round(1).to_string())
def boot(a, b, by):
    ks = Z[by].unique(); dd = (Z[a] - Z[b]); m = {k: dd[Z[by] == k].to_numpy() for k in ks}
    v = [np.concatenate([m[k] for k in rng.choice(ks, len(ks))]).mean() for _ in range(5000)]; return dd.mean(), *np.percentile(v, [2.5, 97.5])
for c in cols[1:]: print(f"model - {c:10s} MAE diff, 95% CI clustered by ISO / by year:", *(tuple(round(x, 2) for x in boot("model", c, k)) for k in ("iso", "year")), " wins", int((Z.model < Z[c]).sum()), "/", len(Z))
for c in ('split_act','price_act'): print(f'model_split - {c}', *(tuple(round(float(x), 2) for x in boot('model_split', c, k)) for k in ('iso', 'year')), 'wins', int((Z.model_split < Z[c]).sum()), '/', len(Z))
Q = Z[Z.iso.isin('ERCOT PJM MISO SPP NWPP SOCO'.split())]; print('coal regions n', len(Q), Q[cols].mean().round(2).to_dict())
ks = Z.iso.unique(); print("model MAE CI", np.percentile([np.concatenate([Z.model[Z.iso == k].to_numpy() for k in rng.choice(ks, 9)]).mean() for _ in range(5000)], [2.5, 97.5]).round(2))
dm, da, lv = R.model - R.mprev, R.act - R.prev, R.prev
print("change r Mt", np.corrcoef(dm, da)[0, 1].round(3), " r pct", np.corrcoef(dm / lv, da / lv)[0, 1].round(3), " slope pct", np.polyfit(da / lv, dm / lv, 1)[0].round(2), " sign", int((np.sign(dm) == np.sign(da)).sum()), "/", len(R), " change MAE pp", (100 * (dm - da).abs() / lv).mean().round(2), " zero-change MAE", (100 * da.abs() / lv).mean().round(2))
b3 = R.price_mod - R.prev; print("change r pct, price baseline (from actual last yr)", np.corrcoef(b3 / lv, da / lv)[0, 1].round(3), " split_mod", np.corrcoef((R.split_mod - R.prev) / lv, da / lv)[0, 1].round(3), "| model minus actual last year", np.corrcoef((R.model - R.prev) / lv, da / lv)[0, 1].round(3))
W = R[["iso", "csh_model", "csh_last", "csh_price", "csh_stack"]].copy(); W.iloc[:, 1:] = W.iloc[:, 1:].abs(); W = W[W.iso.isin("ERCOT PJM MISO SPP NWPP SOCO".split())]
print("coal share of fossil MWh, abs error pp (coal regions)\n", W.groupby("iso").mean().round(1).to_string(), "\n", W.iloc[:, 1:].mean().round(2).to_dict())
for c in ("csh_last", "csh_price"):
    d = W.csh_model - W[c]; ks = W.iso.unique(); v = [np.concatenate([d[W.iso == k].to_numpy() for k in rng.choice(ks, len(ks))]).mean() for _ in range(5000)]
    print("coal share abs error, model minus", c, round(d.mean(), 2), "95% CI by region", np.percentile(v, [2.5, 97.5]).round(2), "wins", int((d < 0).sum()), "/", len(d))
