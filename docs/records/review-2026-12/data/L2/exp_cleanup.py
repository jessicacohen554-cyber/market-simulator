"""L2 experiment: which simplex settings finish the stitched basis fastest.

usage: exp_cleanup.py CAP.pkl PASS CUTS OVERLAP NPROC
"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

path, which, cuts, ov, npr = sys.argv[1], sys.argv[2], [int(v) for v in sys.argv[3].split(",")], int(sys.argv[4]), int(sys.argv[5])
lp, co2, *_ = L.get(path, which)
m = dict(np.load(path.replace(".pkl", f"_{which}_mono.npz")))
print(path.split("/")[-1], "mono it", int(m["it"]), "cpu %.1f" % m["cpu"])
s, _ = L.solve_split(lp, cuts, ov, npr)
s = s[0]
print("R1 cpu sum %.1f max %.1f" % (sum(s["t_run"]), max(s["t_run"])))
for name, opt in {"default": {}, "no perturbation": dict(dual_simplex_cost_perturbation_multiplier=0.0),
                  "primal": dict(simplex_strategy=4),
                  "primal no pert": dict(simplex_strategy=4, primal_simplex_bound_perturbation_multiplier=0.0)}.items():
    w = L.solve_mono(lp, basis=(s["cs"], s["rs"]), time_limit=150.0, **opt)
    c = L.compare(lp, m, w, co2)
    print("  %-16s it %6d cpu %6.1f %s dobj %.1e priceMAE %.1e" % (name, w["it"], w["cpu"], w["status"], c["dobj_rel"], c["price_mae"]), flush=True)
