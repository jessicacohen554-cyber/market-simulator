"""L2 experiment: does another optimal P0 vertex change P1's own inputs, and so its prices and CO2?

usage: exp_p0tie.py basis CAP.pkl CUTS OUT.npz      write the stitched P0 basis (feeds capture_lp.py via L2_P0_BASIS)
       exp_p0tie.py cmp COLD_p1.pkl STITCHED_p1.pkl  solve both P1 LPs cold and compare
"""

import sys

import numpy as np

sys.path.insert(0, __file__.rsplit("/", 1)[0])
import splitlp as L  # noqa: E402

if sys.argv[1] == "basis":
    lp, *_ = L.get(sys.argv[2], "p0")
    s, _ = L.solve_split(lp, [int(v) for v in sys.argv[3].split(",")], 48, 1)
    s = s[0]
    if len(sys.argv) > 5:  # finish on near-margin columns first (the recommended route), margin in $/MWh
        from exp_final import screened

        s = screened(lp, s["y"], s["cs"], s["rs"], float(sys.argv[5]))
    np.savez(sys.argv[4], cs=s["cs"], rs=s["rs"])
else:
    f3 = lambda d: {k: float("%.3g" % x) for k, x in d.items()}
    a, co2, *_ = L.get(sys.argv[2], "p1")
    x = L.solve_mono(a)
    b, *_ = L.get(sys.argv[3], "p1")
    dc, dl, du = np.abs(a["c"] - b["c"]), np.abs(a["lb"] - b["lb"]), np.abs(a["ub"] - b["ub"])
    du = du[np.isfinite(du)]
    print(sys.argv[2].split("/")[-1], "P1 inputs moved: cost %d of %d cols (max %.3g $/MWh), lower bound %d, upper %d" % (
        (dc > 1e-6).sum(), dc.size, dc.max(), (dl > 1e-6).sum(), (du > 1e-6).sum()))
    y = L.solve_mono(b)
    print("  P1 result", f3(L.compare(a, x, y, co2)), "TWh %.2f" % (np.maximum(a["rl"][: a["nz"] * a["T"]], 0).sum() / 1e6), flush=True)
