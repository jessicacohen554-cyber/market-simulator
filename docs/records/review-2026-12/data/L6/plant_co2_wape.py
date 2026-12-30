"""L6 zero-LP check: plant-level CO2 error of each keeper, from committed payloads.

Each plant's modelled and actual annual net TWh are both multiplied by the
SAME plant rate, so this isolates plant ALLOCATION error. It is not a check of the
emission rates. Usage: python3 plant_co2_wape.py <repo_root> <fossil_co2_rates.csv> [e_ann|c_ann]
"""
import base64, glob, gzip, json, os, re, sys
import pandas as pd

root, rates_path = sys.argv[1:3]
BASIS = sys.argv[3] if len(sys.argv) > 3 else "e_ann"  # e_ann = EIA-923 net, c_ann = CAMPD
rates = pd.read_csv(rates_path)
reg = {}
for f in glob.glob(f"{root}/frontend/data/backcast/registry/*.json"):
    d = json.load(open(f))
    reg[d.get("iso", "?").upper()] = os.path.basename(f)[:-5]
print("iso,year,plants,actual_co2_mt,net_err_pct,plant_abs_err_pct,class_abs_err_pct,median_plant_r_energy_wtd")
for iso, rid in sorted(reg.items()):
    t = open(f"{root}/frontend/data/backcast/runs/{rid}.js").read()
    p = json.loads(gzip.decompress(base64.b64decode(re.search(r'=\s*"([^"]+)"', t).group(1))))
    for y in ("2022", "2023", "2024", "2025"):
        if y not in p["years"]:
            continue
        mp = p["years"][y]["plants"]
        b = json.loads(gzip.open(f"{root}/frontend/data/backcast/bench/{iso}/{y}.json.gz").read())["bench"]["plants"]
        r = rates[rates.year == int(y)].set_index("plant_id").co2_kg_per_mwh_net.to_dict()
        rows = []
        for k, bp in b.items():
            m = mp.get(k)
            code = int(re.match(r"\d+", k).group(0))
            if m is None or bp.get("nodata") or bp.get(BASIS) is None or code not in r:
                continue
            rows.append((bp["group"], m["m_ann"], bp[BASIS], r[code] / 1000, m.get("r")))
        d = pd.DataFrame(rows, columns=["g", "m", "c", "ef", "r"])
        d["mc"], d["cc"] = d.m * d.ef, d.c * d.ef
        tot = d.cc.sum()
        cls = d.groupby("g")[["mc", "cc"]].sum()
        q = d.dropna(subset=["r"]).sort_values("r")
        cum = q.c.cumsum() / q.c.sum()
        med = q.r[cum >= 0.5].iloc[0] if len(q) else float("nan")
        print(f"{iso},{y},{len(d)},{tot:.1f},{100*(d.mc.sum()/tot-1):+.1f},"
              f"{100*(d.mc-d.cc).abs().sum()/tot:.1f},{100*(cls.mc-cls.cc).abs().sum()/tot:.1f},{med:.2f}")
