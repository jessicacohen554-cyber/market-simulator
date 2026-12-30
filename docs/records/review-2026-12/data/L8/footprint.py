"""L8 step 2: benchmark plant membership per ISO-year, from the scorer's own function (argv[1] = scratch dir)."""
import glob, json, sys, importlib
import pandas as pd
sys.path[:0] = ["src", ".", "scripts"]
rcf = importlib.import_module("scripts.run_calibration_full")
r = []
for f in sorted(glob.glob("results/calibration/*/run_config_20*.json")):
    y = int(f[-9:-5]); c = json.load(open(f)); sc = c["scenario_config"]
    iso = next(i for i in "ERCOT CAISO PJM MISO NYISO NEISO SPP NWPP SOCO".split() if i.lower() in f.split("/")[2])
    u = bool(sc.get("benchmark_membership_vintage_union", False))
    s = rcf._iso_plant_ids(iso, y, u); print(iso, y, u, len(s), flush=True)
    r += [(iso, y, int(p)) for p in s]
pd.DataFrame(r, columns=["iso", "year", "plant_id"]).to_parquet(sys.argv[1] + "/footprint.parquet")
