"""L2 experiment: newer HiGHS algorithms on a dumped LP. Run in a venv with highspy[extras]==1.16.1.

dump:  exp_ipm.py dump CAP.pkl PASS LP.npz H0 H1      (repo venv; monolithic window H0..H1)
solve: exp_ipm.py solve LP.npz solver crossover presolve threads time_limit
"""

import sys
import time

import numpy as np
import scipy.sparse as sp

if sys.argv[1] == "dump":
    sys.path.insert(0, __file__.rsplit("/", 1)[0])
    import splitlp as L

    lp, *_ = L.get(sys.argv[2], sys.argv[3])
    A = lp["A"].tocsr()
    np.savez(sys.argv[4], d=A.data, i=A.indices, p=A.indptr, n=lp["c"].size, nzT=lp["nz"] * lp["T"], **{k: lp[k] for k in ("c", "lb", "ub", "rl", "ru")})
    sys.exit()
import highspy  # noqa: E402

z = np.load(sys.argv[2])
solver, cross, pre, thr, lim = sys.argv[3], sys.argv[4], sys.argv[5], int(sys.argv[6]), float(sys.argv[7])
h = highspy.Highs()
for k, v in dict(solver=solver, run_crossover=cross, presolve=pre, threads=thr, time_limit=lim, output_flag=False).items():
    h.setOptionValue(k, v)
n = int(z["n"])
h.addCols(n, z["c"], z["lb"], z["ub"], 0, np.zeros(n, np.int32), np.array([], np.int32), np.array([]))
h.addRows(z["rl"].size, z["rl"], z["ru"], z["d"].size, z["p"][:-1].astype(np.int32), z["i"].astype(np.int32), z["d"])
t, u = time.perf_counter(), time.process_time()
h.run()
t, u = time.perf_counter() - t, time.process_time() - u
i = h.getInfo()
print(h.version(), solver, "cross", cross, "presolve", pre, "thr", thr, "wall %.1f cpu %.1f" % (t, u), h.modelStatusToString(h.getModelStatus()),
      "obj %.4f" % h.getObjectiveValue(), "ipm %d cross %d simplex %d pdlp %d" % (i.ipm_iteration_count, i.crossover_iteration_count, i.simplex_iteration_count, i.pdlp_iteration_count), flush=True)
s = h.getSolution()
y = np.array(s.row_dual)[: int(z["nzT"])]
f = sys.argv[2].replace(".npz", "_ref.npy")
if solver == "simplex":
    np.save(f, y)
else:
    try:
        r = np.load(f)
        print("   price MAE vs simplex %.4g max %.3g share moved>0.01 %.3g" % (np.abs(y - r).mean(), np.abs(y - r).max(), (np.abs(y - r) > 0.01).mean()))
    except FileNotFoundError:
        pass
