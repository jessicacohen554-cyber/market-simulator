"""L8 step 5: per-unit max capacity over the year (undoes outage derates), for the simple-stack baseline."""
import glob, re, sys
import pandas as pd, pyarrow.parquet as pq, pyarrow.compute as pc
rows = []
for f in sorted(glob.glob("results/calibration/*/hourly/unit_marginal_*.parquet")):
    iso = next(i for i in "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split() if i.lower() in f.split("/")[2]); pf = pq.ParquetFile(f); P = []
    for g in range(pf.num_row_groups):
        t = pf.read_row_group(g, columns=["unit_id", "plant_code", "plant_group", "fuel", "cap_mw"])
        for c in ["unit_id", "plant_group", "fuel"]: t = t.set_column(t.schema.get_field_index(c), c, pc.cast(t[c], "string"))
        t = t.filter(pc.is_in(t["fuel"], value_set=__import__("pyarrow").array(["coal", "gas_cc", "gas_ct", "gas_st"])))
        P.append(t.group_by(["unit_id", "plant_code", "plant_group", "fuel"]).aggregate([("cap_mw", "max")]).to_pandas())
    d = pd.concat(P).groupby(["unit_id", "plant_code", "plant_group", "fuel"], as_index=False).cap_mw_max.max(); d["iso"] = iso; d["year"] = int(re.search(r"(\d{4})\.parquet", f).group(1)); rows.append(d)
pd.concat(rows).to_parquet(sys.argv[1] + "/caps.parquet")
