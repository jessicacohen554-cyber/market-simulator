"""L2 experiment: monolithic vs month-split + stitched basis on one captured pass.

usage: exp_split.py CAP.pkl PASS "0,744,1416,2184" OVERLAP NPROC [T]
"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path, which, cuts, ov, npr = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5])
lp, co2, cap, hr = L.get(path, which)
del cap
A = lp["A"]
lo, hi = L.row_hours(lp)
sp = hi - lo
v, n = np.unique(sp[sp > 1], return_counts=True)
print("%s %s rows %d cols %d nnz %d ngen %d | adjacent-hour rows %d | long rows {span:count} %s"
      % (path.split("/")[-1], which, *A.shape, A.nnz, lp["lay"].n_gen, (sp == 1).sum(), dict(list(zip(v.tolist(), n.tolist()))[-6:])), flush=True)
f3 = lambda d: {k: float("%.3g" % x) for k, x in d.items()}
s, info = L.solve_split(lp, cuts, ov, npr)
s = s[0]
print("SPLIT blocks %d ov %d wall %.1f cpu %s sum %.1f max %.1f | it sum %d max %d %s | rss GB %.2f" % (
    len(cuts) - 1, ov, info["wall"], np.round(s["t_run"], 1).tolist(), sum(s["t_run"]), max(s["t_run"]), sum(s["it"]),
    max(s["it"]), s["status"], max(b["rss"] for b in info["blocks"].values())))
k = L.kkt(lp, s["x"], s["y"])
print("  certificate of the stitched point:", f3(k), flush=True)
w = L.solve_mono(lp, basis=(s["cs"], s["rs"]))
print("CLEANUP it %d cpu %.1f load %.1f read %.1f %s obj %.6f | basics %d/%d" % (
    w["it"], w["cpu"], w["t_load"], w["t_read"], w["status"], w["obj"], (s["cs"] == 1).sum() + (s["rs"] == 1).sum(), A.shape[0]), flush=True)
m = L.solve_mono(lp)
print("MONO it %d cpu %.1f load %.1f read %.1f %s obj %.6f" % (m["it"], m["cpu"], m["t_load"], m["t_read"], m["status"], m["obj"]))
print("  split alone vs mono :", f3(L.compare(lp, m, s, co2)))
print("  after cleanup vs mono:", f3(L.compare(lp, m, w, co2)))
