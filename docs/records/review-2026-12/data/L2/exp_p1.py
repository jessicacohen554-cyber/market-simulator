"""L2 experiment: the P1 pass. usage: exp_p1.py CAP_with_p0_and_p1.pkl CUTS OVERLAP NPROC

Compares, on P1's LP: cold monolith (today, bridge ISOs) | monolith seeded with P0's monolithic basis
(the repo's opt-in seed) | split P1 blocks + stitched basis + clean-up.
"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path, cuts, ov, npr = sys.argv[1], [int(v) for v in sys.argv[2].split(",")], int(sys.argv[3]), int(sys.argv[4])
lp0, co2, *_ = L.get(path, "p0")
m0 = L.solve_mono(lp0)
print(path.split("/")[-1], "P0 mono it %d cpu %.1f" % (m0["it"], m0["cpu"]), flush=True)
b0 = (m0["cs"], m0["rs"])
del lp0, m0
lp, co2, *_ = L.get(path, "p1")
f3 = lambda d: {k: float("%.3g" % x) for k, x in d.items()}
m = L.solve_mono(lp)
print("P1 cold mono it %d cpu %.1f obj %.4f" % (m["it"], m["cpu"], m["obj"]), flush=True)
w = L.solve_mono(lp, basis=b0)
print("P1 seeded by P0 basis it %d cpu %.1f" % (w["it"], w["cpu"]), f3(L.compare(lp, m, w, co2)), flush=True)
s, i = L.solve_split(lp, cuts, ov, npr)
s = s[0]
print("P1 split cpu sum %.1f max %.1f %s" % (sum(s["t_run"]), max(s["t_run"]), s["status"]), f3(L.kkt(lp, s["x"], s["y"])))
print("   split alone vs mono", f3(L.compare(lp, m, s, co2)), flush=True)
w = L.solve_mono(lp, basis=(s["cs"], s["rs"]))
print("P1 cleanup it %d cpu %.1f load %.1f read %.1f" % (w["it"], w["cpu"], w["t_load"], w["t_read"]), f3(L.compare(lp, m, w, co2)), flush=True)
