"""L2: replay a keeper's recipe and capture the LP inputs of P0 and/or P1 (no src edit).

usage: capture_lp.py BUNDLE YEAR HOURS OUT.pkl kw|p0|p1 [key=val ...]
  kw = stop at the P0 seam and store only the LP kwargs census (zero LP)
  p0 = store P0 inputs, stop        p1 = also run P0 (monolithic) and store P1 inputs
Set MARKET_SIM_DATA_ROOT to a root holding data/raw and data/clean.
"""

import json
import os
import pickle
import sys
from pathlib import Path

sys.path.insert(0, os.getcwd())
sys.path.insert(0, os.path.join(os.getcwd(), "src"))
for k, v in {"MARKET_SIM_HIGHS_THREADS": "1", "MARKET_SIM_WARMSTART": "1",
             "MARKET_SIM_WARMSTART_XYEAR": "0", "MARKET_SIM_P1_BASIS_SEED": "0"}.items():
    os.environ[k] = v

import market_sim.pipeline.solve as S  # noqa: E402
from scripts.capture_keeper_goldens import build_solve_kwargs, drop_dead_config_keys  # noqa: E402
from scripts.run_calibration import _load_reference  # noqa: E402
from scripts.run_calibration_full import solve_and_persist  # noqa: E402

bundle, year, hours, out, mode = Path(sys.argv[1]), int(sys.argv[2]), int(sys.argv[3]), sys.argv[4], sys.argv[5]
CAP = {}


class Done(BaseException):
    """Raised to leave the pipeline once the LP inputs are stored."""


Orig = S.DispatchModel


class Rec(Orig):
    """DispatchModel that records its constructor inputs and the cost it is solved with."""

    def __init__(self, fleet, demand, **kw):
        """Record inputs, then build unless the mode stops here."""
        n = "p1" if "p0" in CAP else "p0"
        CAP[n] = dict(fleet=fleet, demand=demand, kw=kw)
        self._n = n
        if n == "p0" and mode in ("kw", "p0"):
            return
        if n == "p1":
            return
        super().__init__(fleet, demand, **kw)

    def solve(self, mc=None, **k):
        """Record the cost vector input; stop at the last LP wanted."""
        if self._n == "p0" and "mc" in CAP["p0"]:  # live-model P1 (same matrix, new cost)
            CAP["p1"] = dict(CAP["p0"], mc=mc)
            raise Done
        CAP[self._n]["mc"] = mc
        if self._n == "p1" or mode in ("kw", "p0"):
            raise Done
        if os.environ.get("L2_P0_BASIS"):  # start P0 from a stitched basis: same LP, possibly another tie vertex
            import highspy
            import numpy as np
            z = np.load(os.environ["L2_P0_BASIS"])
            b, st = highspy.HighsBasis(), {int(q): q for q in highspy.HighsBasisStatus.__members__.values()}
            assert z["cs"].size == self._h.getNumCol() and z["rs"].size == self._h.getNumRow()
            b.col_status, b.row_status = [st[int(v)] for v in z["cs"]], [st[int(v)] for v in z["rs"]]
            b.valid, b.alien = True, True
            print("P0 from stitched basis:", self._h.setBasis(b), flush=True)
        r = super().solve(mc=mc, **k)
        print("P0 iterations", self._h.getInfo().simplex_iteration_count, flush=True)
        CAP["p0_stats"] = dict(t=r.solve_time, obj=r.objective_value)
        print("P0", CAP["p0_stats"], flush=True)
        return r


def _cold(fleet, demand, mc=None, **kw):
    """The cold P1 route goes through solve_dispatch, which builds its own model."""
    CAP["p1"] = dict(fleet=fleet, demand=demand, mc=mc, kw={k: v for k, v in kw.items() if k != "full_extract"})
    raise Done


S.DispatchModel = Rec
S.solve_dispatch = _cold
meta = json.loads((bundle / "meta.json").read_text())
kwargs, _ = build_solve_kwargs(meta, solve_and_persist)
drop_dead_config_keys(kwargs)
for kv in sys.argv[6:]:  # e.g. pjm_da_virtual_bids=False (licensed corpus absent in a clone)
    k, v = kv.split("=")
    kwargs[k] = json.loads(v.lower())
    print("OVERRIDE", k, kwargs[k])
iso = meta["iso"]
try:
    solve_and_persist([year], iso, hours, _load_reference(), commitment=bool(meta["commitment"]),
                      screen_coal=bool(meta["commitment_screen_coal"]),
                      run_dir=Path(out).parent / f"run_{iso}", note="L2 capture", **kwargs)
except Done:
    pass
CAP["iso"], CAP["year"], CAP["hours"] = iso, year, hours
if mode == "kw":
    import numpy as np
    c = CAP["p0"]
    print("CENSUS", iso, year, "n_gen", c["fleet"].n_gen, "zones", c["demand"].shape)
    for k, v in sorted(c["kw"].items()):
        if v is None:
            continue
        a = np.asarray(v) if not isinstance(v, (list, dict, tuple)) else None
        print("  ", k, a.shape if a is not None and a.ndim else (v if a is not None and a.dtype != object else type(v).__name__ + (f" len{len(v)}" if hasattr(v, "__len__") else "")))
pickle.dump(CAP, open(out, "wb"), protocol=5)
print("stored", out, flush=True)
