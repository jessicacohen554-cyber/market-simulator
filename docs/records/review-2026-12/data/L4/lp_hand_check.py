"""L4: run scripts/run_calibration.py on a short horizon, intercept every LP solve, and re-check it independently.

Usage: python lp_hand_check.py --iso ERCOT --year 2023 --hours 168      (arguments pass straight to run_calibration)
   or: python lp_hand_check.py --replay results/calibration/<bundle> YEAR HOURS SCRATCH_DIR    (the keeper's own recipe, short horizon)
Checks, per solve (P0 and P1), using only the inputs handed to the LP and the returned dispatch:
  A energy balance by zone-hour rebuilt from named arrays      B storage: SOC recursion (cyclic), power and energy limits
  C thermal / wind / solar / flow bounds                       D objective = recomputed cost of the returned dispatch
  E price = marginal cost of a unit that is strictly inside its bounds in that zone-hour
  F the solver's own LP: primal feasibility, dual feasibility and duality gap recomputed with scipy from the raw matrix
"""
import sys, runpy, inspect
from pathlib import Path
import numpy as np, scipy.sparse as sp
REPO = Path(__file__).resolve().parents[5]; sys.path[:0] = [str(REPO/"src"), str(REPO), str(REPO/"scripts")]
from market_sim.model.lp import model as M

_init, _solve = M.DispatchModel.__init__, M.DispatchModel.solve
_sig = inspect.signature(_init)
def init(self, *a, **k):
    b = _sig.bind(self, *a, **k); b.apply_defaults(); self._l4 = dict(b.arguments); _init(self, *a, **k)
def solve(self, *a, **k):
    r = _solve(self, *a, **k)
    try: check(self, r, k.get("mc", a[0] if a else None))
    except Exception as e:
        import traceback; traceback.print_exc(); print("L4 CHECK ERROR", e)
    return r
_mer = M.DispatchModel._marginal_emission_rate
def mer(self, *a, **k):
    """solve() re-runs the LP with an emissions objective here, so the priced LP and its solution are copied first."""
    h = next(v for v in vars(self).values() if type(v).__name__ in ("Highs", "_Highs"))
    lp, s = h.getLp(), h.getSolution(); am = lp.a_matrix_; n, k_ = lp.num_col_, lp.num_row_
    A = (sp.csc_matrix if "Colwise" in str(am.format_) else sp.csr_matrix)((np.array(am.value_), np.array(am.index_), np.array(am.start_)), shape=(k_, n))
    self._l4s = [np.array(v) for v in (lp.col_cost_, lp.col_lower_, lp.col_upper_, lp.row_lower_, lp.row_upper_, s.col_value, s.row_dual)] + [A]
    return _mer(self, *a, **k)
M.DispatchModel.__init__, M.DispatchModel.solve, M.DispatchModel._marginal_emission_rate = init, solve, mer

def check(m, r, mc):
    d = m._l4; L = m.layout; T = m.T; f = d["fleet"]; dem = np.asarray(d["demand"], float)
    c, lo, up, rl, ru, x, y, A = m._l4s; k, n = A.shape
    print(f"\n=== L4 {r.status}: {n:,} columns x {k:,} rows, {A.nnz:,} nonzeros, T={T}, solve {r.solve_time:.1f}s, VOLL-hours {int((np.asarray(r.slack)>1e-6).any(0).sum())}")
    # F
    Ax = A @ x; z = c - A.T @ y
    pf = max(np.max(np.maximum(lo-x, x-up)), np.max(np.maximum(rl-Ax, Ax-ru)))
    fin = lambda v: np.abs(v) < 1e20
    dfeas = max(np.max(np.where(~fin(lo), np.maximum(z, 0), 0)), np.max(np.where(~fin(up), np.maximum(-z, 0), 0)))
    with np.errstate(invalid="ignore"):
        dual = np.sum(np.where(z > 0, np.where(fin(lo), z*np.where(fin(lo), lo, 0), 0), np.where(fin(up), z*np.where(fin(up), up, 0), 0))) \
             + np.sum(np.where(y > 0, np.where(fin(rl), rl, 0)*y, np.where(fin(ru), ru, 0)*y))
    print(f"F  primal infeasibility {pf:.2e}   dual infeasibility {dfeas:.2e}   c.x {c@x:,.4f}   dual objective {dual:,.4f}   gap {abs(c@x-dual)/max(1,abs(c@x)):.1e}")
    # A
    P = np.asarray(r.dispatch); zi = np.asarray(f.zone_idx); Z = dem.shape[0]
    gen = np.zeros_like(dem); np.add.at(gen, zi, P)
    bal = gen + r.wind_dispatched + r.solar_dispatched + r.slack - r.dump - dem
    zs = None
    if r.storage_soc is not None:
        zs = np.asarray(d["storage_zone_idx"]); np.add.at(bal, zs, np.asarray(r.storage_discharge) - np.asarray(r.storage_charge))
    if r.flows is not None:
        inc = d["incidence"]; inc = inc.toarray() if sp.issparse(inc) else np.asarray(inc)
        bal = bal + inc @ np.asarray(r.flows)
    if d.get("link_loss") is not None:  # receiving end of a lossy one-way link gains (1 - loss) x flow
        from market_sim.model.loss_demand import zonal_loss_dissipation
        lost = zonal_loss_dissipation(np.asarray(r.flows), d["incidence"], d["link_loss"])
        print(f"A'' with link losses taken off: max |zone-hour residual| {np.abs(bal-lost).max():.2e} MW; losses {lost.sum()/dem.sum():.2%} of energy")
    ez = (A[:Z*T] @ x - rl[:Z*T]).reshape(T, Z).T; own = bal - (A[:Z*T] @ x - 0).reshape(T, Z).T + dem  # what the LP rows carry beyond my rebuild
    print(f"A' LP energy rows: residual {np.abs(ez).max():.1e}; RHS vs demand differs by max {np.abs(rl[:Z*T].reshape(T,Z).T-dem).max():.3f} MW ({(rl[:Z*T].sum()-dem.sum())/dem.sum():+.2%} of energy); "
          f"terms outside the textbook balance: max {np.abs(own).max():.1f} MW, {own.sum()/dem.sum():+.2%} of energy; zones {[int(q) for q in np.where(np.abs(own).max(1)>1e-3)[0]]}")
    print(f"A  energy balance, max |zone-hour residual| {np.abs(bal).max():.2e} MW of peak {dem.sum(0).max():,.0f} MW")
    # B
    if zs is not None:
        S, C, D = map(np.asarray, (r.storage_soc, r.storage_charge, r.storage_discharge))
        ec, ed = (np.broadcast_to(np.asarray(d[q], float), (S.shape[0],)) for q in ("eta_chg", "eta_dis"))
        print(f"B  {S.shape[0]} storage units: SOC recursion residual {np.abs(S-np.roll(S,1,1)-ec[:,None]*C+D/ed[:,None]).max():.2e} MWh; min SOC {S.min():.2e}; "
              f"round trip {(D.sum()/max(C.sum(),1e-9)):.4f} vs eta {np.average(ec*ed, weights=C.sum(1)+1e-9):.4f}; hours charging and discharging at once {int(((C>1e-4)&(D>1e-4)).sum())}")
    # C
    capx = np.asarray(f.pmax)[:, None]*np.asarray(f.availability); pcol = x.reshape(T, -1)[:, L._p_off:L._w_off].T
    ub = up.reshape(T, -1)[:, L._p_off:L._w_off].T; lb = lo.reshape(T, -1)[:, L._p_off:L._w_off].T
    print(f"C  P above pmax*availability by at most {np.max(P-capx):.2e} MW; below its floor {np.max(lb-P):.2e}; LP upper bound vs pmax*availability differs by {np.abs(ub-capx).max():.2e}; "
          f"min wind/solar {min(np.min(r.wind_dispatched), np.min(r.solar_dispatched)):.2e}; energy at floors {100*np.minimum(P,lb).sum()/P.sum():.1f}%")
    # D
    cb = c.reshape(T, -1); xb = x.reshape(T, -1)
    if mc is not None:
        th = float((np.asarray(mc)*P).sum()); names = [("wind", L._w_off, L._s_off), ("solar", L._s_off, L._chg_off), ("charge", L._chg_off, L._dis_off), ("discharge", L._dis_off, L._soc_off),
              ("flow", L._flow_off, L._slack_off), ("slack", L._slack_off, L._dump_off), ("dump", L._dump_off, L._reserve_off), ("reserve/other", L._reserve_off, cb.shape[1])]
        parts = {q: float((cb[:, i:j]*xb[:, i:j]).sum()) for q, i, j in names}
        print(f"D  thermal mc.P {th:,.2f} + {({q: round(v,2) for q, v in parts.items() if v})} = {th+sum(parts.values()):,.4f}  vs solver {r.objective_value:,.4f}")
        # E
        inner = (P > lb+1e-4) & (P < ub-1e-4); pr = np.asarray(r.prices); e = np.where(inner, np.abs(np.asarray(mc)-pr[zi]), np.nan)
        hit = np.zeros_like(pr, bool); np.logical_or.at(hit, zi, np.where(inner, e < 1e-4, False))
        has = np.zeros_like(pr, bool); np.logical_or.at(has, zi, inner)
        gi, ti = np.where(inner & (e >= 1e-4)); cols = ti*L.vars_per_hour + L._p_off + gi; sub = A.tocsc()[:, cols]
        other = sub[Z*T:].multiply(np.abs(y[Z*T:])[:, None] > 1e-7); expl = np.asarray((other != 0).sum(0)).ravel() > 0
        lossc = np.abs(np.asarray(sub[:Z*T].sum(0)).ravel() - 1) > 1e-9
        rebuilt = np.asarray(sub.T @ y).ravel() - np.asarray(mc)[gi, ti]
        extra = f"off-price unit-hours {gi.size}: carry a binding non-energy row {int(expl.sum())}, energy coefficient not 1 {int(lossc.sum())}, neither {int((~expl & ~lossc).sum())}; |mc - all duals| max {np.abs(rebuilt).max() if gi.size else 0:.1e}"
        print(f"E  interior unit-hours {inner.sum():,}; |mc-price| < $0.0001 in {100*np.nanmean(np.where(inner, e<1e-4, np.nan)):.2f}%, max gap ${np.nanmax(e) if inner.any() else 0:.4f}; "
              f"zone-hours with an interior unit {has.sum()}/{has.size}, matched by one {hit.sum()}; price {pr.min():.2f}..{pr.max():.2f}, mean {pr.mean():.2f}; {extra}")

if __name__ == "__main__":
    if sys.argv[1] == "--replay":
        import json, shutil
        b, yr, hrs, out = sys.argv[2:6]; tmp = Path(out)/"recipe"; shutil.rmtree(tmp, ignore_errors=True); tmp.mkdir(parents=True)
        for q in Path(b).glob("*.json"): shutil.copy(q, tmp)
        meta = json.loads((tmp/"meta.json").read_text()); meta["hours"] = int(hrs); (tmp/"meta.json").write_text(json.dumps(meta))
        sys.argv = [str(REPO/"scripts/replay_keeper.py"), str(tmp), "--years", yr, "--out-dir", str(Path(out)/"bundle")]
        runpy.run_path(sys.argv[0], run_name="__main__"); sys.exit()
    sys.argv = [str(REPO/"scripts/run_calibration.py")] + sys.argv[1:]
    runpy.run_path(sys.argv[0], run_name="__main__")
