"""L2 side check: do equally optimal solutions of one P1 LP give different prices? usage: dual_ties.py CAP_p1.pkl"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

lp0, *_ = L.get(sys.argv[1], "p0")
a0 = L.solve_mono(lp0)
del lp0
lp, *_ = L.get(sys.argv[1], "p1")
a = L.solve_mono(lp)
b = L.solve_mono(lp, basis=(a0["cs"], a0["rs"]))
nz, T = lp["nz"], lp["T"]
for n, s in (("cold", a), ("seeded", b)):
    print(n, "obj %.6f" % s["obj"], "certificate gap %.1e viol %.1e" % (L.kkt(lp, s["x"], s["y"])["gap_rel"], L.kkt(lp, s["x"], s["y"])["viol_max"]))
P, Q = a["y"][: nz * T].reshape(T, nz), b["y"][: nz * T].reshape(T, nz)
D = Q - P
h = np.flatnonzero(np.abs(D).max(1) > 0.01)
print("mean price cold %.3f seeded %.3f | zone-hours moved %.2f%% | hours %d of %d | 5 days with most: %s" % (
    P.mean(), Q.mean(), 100 * (np.abs(D) > 0.01).mean(), h.size, T, np.unique(h // 24, return_counts=True)[0][np.argsort(-np.unique(h // 24, return_counts=True)[1])][:5]))
w = np.maximum(lp["rl"][: nz * T], 0).reshape(T, nz)
print("load by zone", np.round(w.mean(0)).tolist(), "| load-weighted mean |change| %.4f, mean change %.4f" % ((np.abs(D) * w).sum() / w.sum(), (D * w).sum() / w.sum()))
i = np.argsort(-np.abs(D).max(1))[:8]
for t in i:
    print("  hour", t, "cold", np.round(P[t], 1).tolist(), "seeded", np.round(Q[t], 1).tolist())
