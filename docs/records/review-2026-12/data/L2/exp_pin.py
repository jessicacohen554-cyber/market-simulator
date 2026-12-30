"""L2 experiment, mode B: two parallel rounds, no monolithic solve, certified by the full-LP duality gap.

usage: exp_pin.py CAP.pkl PASS CUTS OVERLAP NPROC   (needs MONO npz from a first run; solves it once and caches)
"""

import os
import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path, which, cuts, ov, npr = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5])
lp, co2, cap, hr = L.get(path, which)
f3 = lambda d: {k: float("%.3g" % x) for k, x in d.items()}
mp = path.replace(".pkl", f"_{which}_mono.npz")
if os.path.exists(mp):
    m = dict(np.load(mp))
else:
    m = L.solve_mono(lp)
    print("MONO it %d cpu %.1f" % (m["it"], m["cpu"]), flush=True)
    np.savez(mp, **{k: m[k] for k in ("x", "y", "cs", "rs", "it", "cpu")})
lo, hi = L.row_hours(lp)
sp = hi - lo
long = np.flatnonzero(sp > 745)
y = m["y"][long]
print(path.split("/")[-1], "long rows", long.size, "with |dual|>1e-6:", int((np.abs(y) > 1e-6).sum()), "mono it", int(m["it"]), "cpu %.1f" % float(m["cpu"]))
s1, i1 = L.solve_split(lp, cuts, ov, npr)
x = L.round2_ref(lp, s1[0], cuts)
s2, i2 = L.solve_split(lp, cuts, 0, npr, xref=x, pin=True)
for n, s, i in (("R1", s1[0], i1), ("R2", s2[0], i2)):
    print(n, s["status"], "cpu sum %.1f max %.1f it %d" % (sum(s["t_run"]), max(s["t_run"]), sum(s["it"])), "rss %.2f" % max(b["rss"] for b in i["blocks"].values()))
    print("   certificate", f3(L.kkt(lp, s["x"], s["y"])))
    print("   vs mono    ", f3(L.compare(lp, m, s, co2)), flush=True)
for n, s in (("R1", s1[0]), ("R2", s2[0])):
    w = L.solve_mono(lp, basis=(s["cs"], s["rs"]))
    print("CLEANUP from %s: it %d cpu %.1f load %.1f read %.1f %s basics %+d" % (n, w["it"], w["cpu"], w["t_load"], w["t_read"], w["status"], (s["cs"] == 1).sum() + (s["rs"] == 1).sum() - lp["A"].shape[0]))
    print("   vs mono    ", f3(L.compare(lp, m, w, co2)), flush=True)
