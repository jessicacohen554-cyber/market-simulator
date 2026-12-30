"""L8 step 4: re-score CO2 on corrected benchmarks. argv[1] = scratch dir with step 1-3 outputs.
 s0  as stored on the dashboard
 s1  class volumes x corrected class intensity (plant rate = EIA-923 fuel CO2 / EIA-923 net, no cross-source ratio)
 s2  plant level: (model MWh + measured BTM) x the plant's own-year rate; actual = plant fuel CO2
 s3  as s2 but the plant's PRIOR-year rate (no same-year emission rate in the model side)
 s4  as s2, grid-delivered only (BTM add-back removed from both sides)"""
import glob, gzip, json, sys, importlib
import numpy as np, pandas as pd
sys.path[:0] = ["src", ".", "scripts"]; S = sys.argv[1]
rcf = importlib.import_module("scripts.run_calibration_full"); cv = importlib.import_module("scripts.calibration_verdict")
ISOS = "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split()
FOS = ("COAL", "CC_", "CT_", "ST_", "OTHER_FOSSIL")
gen = rcf.load_monthly_generation()
PA = pd.read_parquet(f"{S}/plant_actuals.parquet"); MU = pd.read_parquet(f"{S}/model_units.parquet")
MU["plant_code"] = MU.plant_code.astype("int64"); z = MU.plant_code == 0; MU.loc[z, "plant_code"] = pd.to_numeric(MU.unit_id[z].str.extract(r"^(\d+)_")[0], errors="coerce").fillna(0).astype(int)
E = pd.read_csv("data/raw/eia-923-generation-fuel/eia923_generation_fuel_2019_2025.csv", usecols=["year", "plant_id"])
runs = {json.load(open(f))["iso"]: json.load(open(f))["id"] for f in glob.glob("frontend/data/backcast/registry/*.json")}
out, cls = [], []; fr = {}
for iso in ISOS:
    art = cv.load_artifacts(runs[iso]); pay = art.get("run") or art.get("payload") or art
    ys = sorted(PA[PA.iso == iso].year.unique())
    for y in ys: fr[iso, y] = rcf._eia923_frame(int(y), gen, iso, False, iso == "PJM")
    if iso == ISOS[0]: print({k: type(v).__name__ for k, v in art.items()})
    for y in ys:
        yp = cv_y = None
        for k in ("payload", "run", "years"):
            if isinstance(art.get(k), dict):
                q = art[k].get("years", art[k]); yp = q.get(str(y)) or q.get(int(y)) or yp
        b = json.load(gzip.open(f"frontend/data/backcast/bench/{iso}/{y}.json.gz"))["bench"]
        I0 = b["co2"]["intensity"]; btm = b["co2"]["btmClass"]; act0 = b["co2"]["egrid"]; mod0 = yp["co2"]["model"]
        Va = {c: v / I0[c] for c, v in b["co2"]["byClass"].items()}
        Vm = {c: yp["gmModel"].get(c, 0) + btm.get(c, 0) for c in Va}
        pa = PA[(PA.iso == iso) & (PA.year == y)].set_index("plant_id"); pl = PA[(PA.iso == iso) & (PA.year == y - 1)].set_index("plant_id")
        ok = lambda d: d[(d.net > 1000) & (d.co2 > 0)].pipe(lambda e: (e.co2 / e.net)).pipe(lambda r: r[(r > .15) & (r < 2.5)])
        r, rl = ok(pa), ok(pl) if len(pl) else pd.Series(dtype=float)
        f = fr[iso, y]; f = f[f.klass.str.startswith(FOS)].copy(); f["r"] = f.plant_id.map(r)
        g = f[f.r.notna() & (f.annual_mwh > 0)]
        # a mixed plant's fuel split matters: coal classes at mixed plants keep plant rate (small); class mean:
        I1 = {c: float((q.r * q.annual_mwh).sum() / q.annual_mwh.sum()) for c, q in g.groupby("klass")}
        s1a = sum(Va[c] * I1.get(c, I0[c]) for c in Va); s1m = sum(Vm[c] * I1.get(c, I0[c]) for c in Va)
        # plant level
        mu = MU[(MU.iso == iso) & (MU.year == y) & MU.fuel.isin(["coal", "gas_cc", "gas_ct", "gas_st", "oil"])]
        mp = mu.groupby(["plant_code", "plant_group"]).mw_sum.sum().div(1e6).reset_index()
        cm = pd.Series(I1)
        def val(rate):
            q = mp.copy(); q["r"] = q.plant_code.map(rate)
            q["r"] = q.r.fillna(q.plant_code.map(r)).fillna(q.plant_group.map(cm)).fillna(.7)
            return float((q.mw_sum * q.r).sum())
        grid_own, grid_lag = val(r), (val(rl) if len(rl) else np.nan)
        btm1 = sum(v * I1.get(c, .5) for c, v in btm.items() if c in Va)
        actP = s1a  # benchmark class volumes at corrected rates (keeps the CAMPD backfill of missing 923 rows)
        out.append(dict(iso=iso, year=y, act0=act0, mod0=mod0, act1=s1a, mod1=s1m, mod2=grid_own + btm1, mod3=grid_lag + btm1, btm=btm1, fuel=pa.co2.sum() / 1e6, cems=pa.cems.sum() / 1e6,
                        modMWh=mp.mw_sum.sum(), gridAct=sum(Va.values()) - sum(v for c, v in btm.items() if c in Va)))
        for c in Va: cls.append(dict(iso=iso, year=y, klass=c, act=Va[c], mod=Vm[c], btm=btm.get(c, 0), I0=I0[c], I1=I1.get(c)))
D = pd.DataFrame(out); C = pd.DataFrame(cls); D.to_parquet(f"{S}/co2_scores.parquet"); C.to_parquet(f"{S}/class.parquet")
D["e0"] = 100 * (D.mod0 / D.act0 - 1); D["e1"] = 100 * (D.mod1 / D.act1 - 1); D["e2"] = 100 * (D.mod2 / D.act1 - 1); D["e3"] = 100 * (D.mod3 / D.act1 - 1)
D["e4"] = 100 * ((D.mod2 - D.btm) / (D.act1 - D.btm) - 1)
D["btm%"] = 100 * D.btm / D.act1
pd.set_option("display.width", 220); print(D.round(1).to_string())
D.round(3).to_csv("docs/records/review-2026-12/data/L8/co2_scores.csv", index=False)
