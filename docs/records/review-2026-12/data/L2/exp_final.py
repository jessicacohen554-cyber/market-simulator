"""L2 experiment: the recommended pipeline, exact by construction.

usage: exp_final.py CAP_p1.pkl CUTS OVERLAP NPROC MARGIN
P0: blocks in parallel -> stitched prices and basis -> one full-horizon LP on the near-margin columns only, warm-started
    -> price every dropped column on the full LP, add any that are wrong-signed, repeat until none.
P1: same screen from P0's prices, warm-started from P0's basis, same price-out loop.
Baseline = today's cold P0 + cold P1.
"""

import sys
import time

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

TOL = 1e-7


def screened(lp, y, cs, rs, g):
    """Solve lp exactly from prices y and basis (cs, rs), carrying only columns within g $/MWh of the margin."""
    vph, T = lp["vph"], lp["T"]
    isP = np.tile(np.arange(vph) < lp["lay"].n_gen, T)
    fixed = lp["ub"] <= lp["lb"]
    d = lp["c"] - lp["A"].T @ y
    movable = isP & ~fixed & (lp["ub"] < L.INF) & (lp["lb"] > -L.INF)
    drop = fixed | (movable & (np.abs(d) > g) & (cs != 1))
    Ac = lp["A"].tocsc()
    side = np.where(d < 0, 1, 0)  # 1 = parked at its upper bound
    tot = dict(cpu=0.0, it=0, rounds=0, prep=0.0, t_load=0.0)
    while True:
        t = time.process_time()
        x = np.where(drop, np.where(side == 1, lp["ub"], lp["lb"]), 0.0)
        x[fixed] = lp["lb"][fixed]
        keep = np.flatnonzero(~drop)
        b = lp["A"] @ x
        sub = dict(A=Ac[:, keep].tocsr(), c=lp["c"][keep], lb=lp["lb"][keep], ub=lp["ub"][keep], rl=lp["rl"] - b, ru=lp["ru"] - b)
        tot["prep"] += time.process_time() - t
        w = L.solve_mono(sub, basis=(cs[keep], rs))
        tot["cpu"] += w["cpu"]
        tot["it"] += w["it"]
        tot["t_load"] += w["t_load"]
        tot["rounds"] += 1
        tot.setdefault("kept", keep.size / drop.size)
        if w["status"] != "Optimal":
            raise RuntimeError(w["status"])
        x[keep] = w["x"]
        cs = np.where(side == 1, 2, 0).astype(np.int8)
        cs[keep], rs, y = w["cs"], w["rs"], w["y"]
        d = lp["c"] - lp["A"].T @ y
        bad = drop & ~fixed & np.where(side == 1, d > TOL, d < -TOL)
        tot.setdefault("wrong", int(bad.sum()))
        if not bad.any():
            return dict(x=x, y=y, cs=cs, rs=rs, **tot)
        drop &= ~bad


if __name__ == "__main__":
    path, cuts, ov, npr = sys.argv[1], [int(v) for v in sys.argv[2].split(",")], int(sys.argv[3]), int(sys.argv[4])
    f3 = lambda d: {k: float("%.2g" % x) for k, x in d.items()}
    lp0, co2, cap, _ = L.get(path, "p0")
    lp1 = L.build(cap["p1"]) if "p1" in cap else None
    del cap
    m0 = L.solve_mono(lp0)
    m1 = L.solve_mono(lp1) if lp1 else None
    print(path.split("/")[-1], "TODAY cold P0 cpu %.1f" % m0["cpu"], "cold P1 cpu %.1f" % m1["cpu"] if m1 else "", flush=True)
    s, i = L.solve_split(lp0, cuts, ov, npr)
    s = s[0]
    print("  P0 blocks: max %.1f sum %.1f cpu" % (max(s["t_run"]), sum(s["t_run"])), flush=True)
    for g in [float(v) for v in sys.argv[5].split(",")]:
        a = screened(lp0, s["y"], s["cs"], s["rs"], g)
        print("  margin %g P0 finish: kept %.0f%% rounds %d wrong %d it %d cpu %.1f (+prep %.1f load %.1f)" % (
            g, 100 * a["kept"], a["rounds"], a["wrong"], a["it"], a["cpu"], a["prep"], a["t_load"]), f3(L.compare(lp0, m0, a, co2)), "gap %.0e" % L.kkt(lp0, a["x"], a["y"])["gap_rel"], flush=True)
        if lp1:
            b = screened(lp1, a["y"], a["cs"], a["rs"], g)
            print("  margin %g P1       : kept %.0f%% rounds %d wrong %d it %d cpu %.1f (+prep %.1f load %.1f)" % (
                g, 100 * b["kept"], b["rounds"], b["wrong"], b["it"], b["cpu"], b["prep"], b["t_load"]), f3(L.compare(lp1, m1, b, co2)), "gap %.0e" % L.kkt(lp1, b["x"], b["y"])["gap_rel"], flush=True)
