"""L2 experiment, mode B with extra rounds: no monolith, blocks only, cuts alternate between month ends and mid-month.

usage: exp_rounds.py CAP.pkl PASS CUTS OVERLAP NPROC ROUNDS   (compares with the cached monolithic solution)
"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path, which, cuts, ov, npr, nr = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5]), int(sys.argv[6])
lp, co2, *_ = L.get(path, which)
m = dict(np.load(path.replace(".pkl", f"_{which}_mono.npz")))
mid = [0, *[(a + b) // 48 * 24 for a, b in zip(cuts[:-1], cuts[1:])], cuts[-1]]
s, i = L.solve_split(lp, cuts, ov, npr)
s, prev, best = s[0], cuts, None
print(path.split("/")[-1], "mono cpu %.1f" % m["cpu"])
for r in range(1, nr + 1):
    if r > 1:
        c = cuts if r % 2 == 0 else mid
        x = L.round2_ref(lp, s, c)
        s, i = L.solve_split(lp, c, 0, npr, xref=x, pin=True)
        s = s[0]
    k = L.kkt(lp, s["x"], s["y"])
    d = L.compare(lp, m, s, co2)
    best = max(best or -np.inf, k["dual"])
    print("  R%d %s cpu sum %.1f max %.1f | viol %.2g gap %.1e bestgap %.1e | dobj %.1e priceMAE %.4f max %.2f moved %.4f dCO2 %.1e resh %.1e" % (
        r, "/".join(sorted(s["status"])), sum(s["t_run"]), max(s["t_run"]), k["viol_max"], k["gap_rel"], (k["primal"] - best) / abs(k["primal"]),
        d["dobj_rel"], d["price_mae"], d["price_max"], d["zh_moved"], d["dco2_rel"], d["reshuffle"]), flush=True)
