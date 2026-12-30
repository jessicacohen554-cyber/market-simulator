"""L2 experiment: 'front-end conditionals'. Remove P1 columns whose P0 price already settles them.

usage: exp_fix.py CAP_p1.pkl MARGIN     A unit-hour is dropped (fixed at 0 / at its bound) when its offer is more than
MARGIN $/MWh away from P0's zonal price net of all other duals; the full-LP duality gap then says if that was safe.
"""

import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path = sys.argv[1]
lp0, co2, *_ = L.get(path, "p0")
m0 = L.solve_mono(lp0)
y0 = m0["y"]
same = lp0["A"].shape
del lp0
lp, *_ = L.get(path, "p1")
assert lp["A"].shape == same
m = L.solve_mono(lp)
print(path.split("/")[-1], "P1 cold it %d cpu %.1f" % (m["it"], m["cpu"]), flush=True)
d = lp["c"] - lp["A"].T @ y0
isP = np.zeros(lp["vph"], bool)
isP[: lp["lay"].n_gen] = True
isP = np.tile(isP, lp["T"])
for g in [float(v) for v in sys.argv[2].split(",")]:
    fixed = lp["ub"] <= lp["lb"]
    lo, up = isP & (d > g) & ~fixed, isP & (d < -g) & ~fixed & (lp["ub"] < L.INF)
    x = np.where(lo | fixed, lp["lb"], np.where(up, lp["ub"], 0.0))
    drop = lo | up | fixed
    keep = np.flatnonzero(~drop)
    t = time.process_time()
    b = lp["A"] @ x
    s = dict(A=lp["A"].tocsc()[:, keep].tocsr(), c=lp["c"][keep], lb=lp["lb"][keep], ub=lp["ub"][keep], rl=lp["rl"] - b, ru=lp["ru"] - b)
    t = time.process_time() - t
    w = L.solve_mono(s)
    if w["status"] != "Optimal":
        print("  margin", g, w["status"])
        continue
    x[keep] = w["x"]
    r = dict(x=x, y=w["y"])
    k, c = L.kkt(lp, x, w["y"]), L.compare(lp, m, r, co2)
    print("  margin %5.1f: columns kept %.0f%% it %d cpu %.1f (slice %.1f) gap %.1e priceMAE %.1e dCO2 %.1e" % (
        g, 100 * keep.size / drop.size, w["it"], w["cpu"], t, k["gap_rel"], c["price_mae"], c["dco2_rel"]), flush=True)
