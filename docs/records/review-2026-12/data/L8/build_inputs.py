"""L8 step 1: compact inputs. Model annual MWh by plant x class (committed unit_marginal sidecars) and measured
annual CEMS CO2 by plant (raw CAMPD hourly). Run from the repo root; writes to the scratch dir given as argv[1]."""
import glob, re, sys
import pandas as pd, pyarrow.parquet as pq, pyarrow.compute as pc

OUT = sys.argv[1]
rows = []
for f in sorted(glob.glob("results/calibration/*/hourly/unit_marginal_*.parquet")):
    bundle = f.split("/")[2]
    iso = next(i for i in "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split() if i.lower() in bundle)
    pf = pq.ParquetFile(f); parts = []
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=["pass", "unit_id", "plant_code", "plant_group", "fuel", "zone", "mw"])
        for c in ["pass", "unit_id", "plant_group", "fuel", "zone"]:
            t = t.set_column(t.schema.get_field_index(c), c, pc.cast(t[c], "string"))
        parts.append(t.group_by(["pass", "unit_id", "plant_code", "plant_group", "fuel", "zone"]).aggregate([("mw", "sum")]).to_pandas())
    d = pd.concat(parts).groupby(["pass", "unit_id", "plant_code", "plant_group", "fuel", "zone"], as_index=False).mw_sum.sum()
    assert set(d["pass"]) == {"P1"}, (f, set(d["pass"]))
    d["iso"], d["year"] = iso, int(re.search(r"(\d{4})\.parquet", f).group(1)); rows.append(d)
pd.concat(rows).to_parquet(f"{OUT}/model_units.parquet")
print("model units done", flush=True)
C = []
for f in sorted(glob.glob("data/raw/campd-unit-level/*_20*.parquet")):
    y = int(re.search(r"_(\d{4})", f).group(1))
    if not 2019 <= y <= 2025: continue
    d = pd.read_parquet(f, columns=["stateCode", "facilityId", "unitId", "primaryFuelInfo", "co2Mass", "heatInput", "grossLoad"])
    g = d.groupby(["stateCode", "facilityId", "unitId", "primaryFuelInfo"], as_index=False, observed=True, dropna=False).sum(); g["year"] = y; C.append(g)
C = pd.concat(C); C["unitId"] = C.unitId.astype(str); C.to_parquet(f"{OUT}/cems.parquet"); print("cems done", len(C))
