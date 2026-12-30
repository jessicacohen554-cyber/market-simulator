"""L2: build the repo's own LP, split it by hour blocks, solve in parallel, stitch, certify, clean up.

Columns are hour-major (layout.py), so hour(col) = col // vph. Everything below works on the finished
CSR matrix, so it holds for every row family the builder can emit.
"""

import os
import pickle
import sys
import time

import numpy as np
import scipy.sparse as sp

REPO = os.environ.get("REPO", "/home/user/market-simulator")
sys.path[:0] = [REPO, REPO + "/src"]
os.environ.setdefault("MARKET_SIM_HIGHS_THREADS", "1")
import highspy  # noqa: E402

INF = highspy.kHighsInf


class _Stop(BaseException):
    pass


class _Recorder:
    """Stands in for highspy.Highs: keeps the arrays the builder hands over."""

    def __init__(self):
        self.d = {}

    def setOptionValue(self, *a):
        """Ignore options."""

    def addCols(self, n, c, lo, up, *a):
        """Keep bounds."""
        self.d.update(lb=np.array(lo), ub=np.array(up))

    def addRows(self, m, lo, up, nnz, st, ix, v):
        """Keep the matrix."""
        n = self.d["lb"].size
        self.d.update(rl=np.array(lo), ru=np.array(up),
                      A=sp.csr_matrix((v, ix, np.append(st, nnz)), shape=(m, n)))

    def changeColsCost(self, n, ix, c):
        """Keep the cost."""
        self.d["c"] = np.array(c)

    def run(self):
        """Stop before any solve."""
        raise _Stop


def build(cap):
    """Return the LP dict (A, c, lb, ub, rl, ru, vph, T, layout) for one captured pass."""
    import market_sim.model.lp.model as M

    real = M.highspy.Highs
    M.highspy.Highs = _Recorder
    try:
        m = M.DispatchModel(cap["fleet"], cap["demand"], **cap["kw"])
        try:
            m.solve(mc=cap["mc"], full_extract=False)
        except _Stop:
            pass
    finally:
        M.highspy.Highs = real
    lp = m._h.d
    lp.update(vph=m.layout.vars_per_hour, T=m.T, lay=m.layout, nz=m.n_zones)
    return lp


def row_hours(lp):
    """First and last hour each row touches."""
    A, vph = lp["A"], lp["vph"]
    h = A.indices // vph
    st = A.indptr[:-1]
    ne = np.diff(A.indptr) > 0
    lo = np.zeros(A.shape[0], int)
    hi = np.zeros(A.shape[0], int)
    lo[ne] = np.minimum.reduceat(h, st[ne])
    hi[ne] = np.maximum.reduceat(h, st[ne])
    return lo, hi


def new_highs(**opt):
    """A HiGHS instance with the repo's production options."""
    h = highspy.Highs()
    for k, v in dict(output_flag=False, threads=1, presolve="off", **opt).items():
        h.setOptionValue(k, v)
    return h


def load(h, A, c, lb, ub, rl, ru):
    """Pass one LP to HiGHS (columns, then rows, as the repo does)."""
    n, A = c.size, A.tocsr()
    h.addCols(n, c, lb, ub, 0, np.zeros(n, np.int32), np.array([], np.int32), np.array([]))
    h.addRows(A.shape[0], rl, ru, A.nnz, A.indptr[:-1].astype(np.int32), A.indices.astype(np.int32), A.data)


_ST = np.array([highspy.HighsBasisStatus(i) for i in range(5)], dtype=object)


def set_basis(h, cs, rs):
    """Install a basis from int status codes."""
    b = highspy.HighsBasis()
    b.col_status, b.row_status = _ST[cs].tolist(), _ST[rs].tolist()
    b.alien = True
    return h.setBasis(b)


def read(h):
    """Return x, y, col/row basis codes, objective, iterations, status."""
    s, b = h.getSolution(), h.getBasis()
    return dict(x=np.array(s.col_value), y=np.array(s.row_dual),
                cs=np.array([int(v) for v in b.col_status], np.int8),
                rs=np.array([int(v) for v in b.row_status], np.int8),
                obj=h.getObjectiveValue(), it=h.getInfo().simplex_iteration_count,
                status=h.modelStatusToString(h.getModelStatus()))


def solve_mono(lp, basis=None, c=None, **opt):
    """Monolithic solve; optional starting basis and cost."""
    t0 = time.perf_counter()
    h = new_highs(**opt)
    load(h, lp["A"], lp["c"] if c is None else c, lp["lb"], lp["ub"], lp["rl"], lp["ru"])
    if basis is not None:
        set_basis(h, *basis)
    t1, u1 = time.perf_counter(), time.process_time()
    h.run()
    t2, u2 = time.perf_counter(), time.process_time()
    r = read(h)
    r.update(t_load=t1 - t0, t_run=t2 - t1, cpu=u2 - u1, t_read=time.perf_counter() - t2)
    return r


def kkt(lp, x, y, c=None):
    """Certificate on the FULL LP: primal violation, and the Lagrangian lower bound from y."""
    c = lp["c"] if c is None else c
    ax = lp["A"] @ x
    pv = np.maximum(np.maximum(lp["rl"] - ax, ax - lp["ru"]), 0)
    # clip y to the sign its finite bounds allow, then bound min c'x over the box
    y = np.where((y > 0) & (lp["rl"] <= -INF), 0, np.where((y < 0) & (lp["ru"] >= INF), 0, y))
    d = c - lp["A"].T @ y
    bnd = np.where(y > 0, lp["rl"], np.where(y < 0, lp["ru"], 0.0))
    lo = np.where(d > 0, lp["lb"], np.where(d < 0, lp["ub"], 0.0))
    small = (np.abs(d) < 1e-7) & (np.abs(lo) >= INF)
    lo = np.where(small, 0, lo)
    dual = float(y @ bnd + d @ lo)
    prim = float(c @ x)
    return dict(primal=prim, dual=dual, gap_rel=(prim - dual) / abs(prim), viol_max=float(pv.max()), viol_rows=int((pv > 1e-5).sum()))


def _levels(lay, vph):
    """Mask (within an hour) of level variables: storage SOC and pond volume."""
    lev = np.zeros(vph, bool)
    lev[lay._soc_off:lay._flow_off] = True
    if lay.n_cascade:
        lev[lay._cas_v_off:lay._cas_v_off + lay.n_cascade // 2] = True
    return lev


def _wrap_rows(sub, cand, w0, w1, vph):
    """Terms that move a level variable (SOC, pond volume) from hour w0-1 (or T-1) to hour w1-1."""
    lev = _levels(_G["lp"]["lay"], vph)
    who = np.flatnonzero(cand)
    if who.size == 0:
        return None
    M = sub[who].tocoo()
    out = (M.col < w0 * vph) | (M.col >= w1 * vph)
    bad = np.unique(M.row[out & ~lev[M.col % vph]])  # ramps, lagged flows: leave them freed
    ok = out & ~np.isin(M.row, bad)
    W = sp.csr_matrix((M.data[ok], (who[M.row[ok]], (w1 - 1 - w0) * vph + M.col[ok] % vph)),
                      shape=(sub.shape[0], (w1 - w0) * vph))
    return W, np.setdiff1d(who, who[bad])


def _child(args):
    """Solve one window; module-level LP is inherited by fork."""
    k, w0, w1, c0, c1, passes = args
    lp, R = _G["lp"], _G["rows"]
    vph, T = lp["vph"], lp["T"]
    t0 = time.perf_counter()
    cw = slice(w0 * vph, w1 * vph)
    lo, hi = R
    inside = (lo >= w0) & (hi < w1)
    adj = ~inside & (hi >= w0) & (lo < w1)
    # coupling rows clipped to the window: columns outside are held at the reference point
    ridx = np.flatnonzero(inside | adj)
    sub = lp["A"][ridx]
    Aw = sub[:, cw]
    rl, ru = lp["rl"][ridx].copy(), lp["ru"][ridx].copy()
    isadj = adj[ridx]
    # Rows that reach outside the window:
    #   cut   = storage / ramp links severed by the window edge (span 1 h, or the cyclic close): freed
    #   price = long rows (annual or cumulative budgets) carried by a price in the cost: freed
    #   rest  = budgets: reference allocation if given, else pro rata by hours inside the window
    lbw, ubw = lp["lb"][cw], lp["ub"][cw]
    if isadj.any() and _G["pin"]:
        # ROUND 2: everything outside the window sits at the round-1 point; level variables at the
        # window's last hour (and at hour 0 when daily pins exist) are fixed there, so blocks fit together.
        lay = lp["lay"]
        lev = _levels(lay, vph)
        lbw, ubw = lbw.copy(), ubw.copy()
        hrs = [w1 - 1] + ([0] if w0 == 0 and _G["daily"] else [])
        for hh in hrs:
            j = (hh - w0) * vph + np.flatnonzero(lev)
            lbw[j] = ubw[j] = _G["xref"][cw][j]
        xo = _G["xref"].copy()
        xo[cw] = 0.0
        out = np.asarray(sub @ xo).ravel()
        rl -= np.where(np.abs(rl) < INF, out, 0)
        ru -= np.where(np.abs(ru) < INF, out, 0)
        nxt = isadj & (lo[ridx] == w1 - 1) & (hi[ridx] == w1)  # link owned by the next block
        nxt |= isadj & (lo[ridx] == 0) & (hi[ridx] == T - 1) & (np.diff(sub.indptr) <= 6) & (w0 > 0)
        price = isadj & _G["priced"][ridx]
        rl[nxt | price], ru[nxt | price] = -INF, INF
        span = hi[ridx] - lo[ridx]
        long = np.flatnonzero(isadj & ~nxt & ~price & (span > 1))
        rl[long] -= 1e-6 * (1 + np.abs(rl[long])) * (np.abs(rl[long]) < INF)
        ru[long] += 1e-6 * (1 + np.abs(ru[long])) * (np.abs(ru[long]) < INF)
    elif isadj.any():
        span = hi[ridx] - lo[ridx]
        cyc = (lo[ridx] == 0) & (hi[ridx] == T - 1) & (np.diff(sub.indptr) <= 6)
        cut = isadj & ((span <= 1) | cyc)
        # daily-cycle pins SOC[24d] = SOC[0]: inside a window the common level is its own first day-start
        nn = np.diff(sub.indptr)
        first = sub.indices[np.minimum(sub.indptr[:-1], sub.nnz - 1)] % vph
        lay = lp["lay"]
        pin = isadj & (nn == 2) & (lo[ridx] == 0) & (first >= lay._soc_off) & (first < lay._flow_off) & ~cut
        pin &= (hi[ridx] >= w0) & (hi[ridx] < w1)
        if pin.any() and w0 > 0:
            d0 = -(-w0 // 24) * 24
            who = np.flatnonzero(pin)
            M = sub[who].tocoo()
            o = M.col < w0 * vph
            Aw = (Aw + sp.csr_matrix((M.data[o], (who[M.row[o]], (d0 - w0) * vph + M.col[o] % vph)), shape=Aw.shape)).tocsr()
        price = isadj & ~cut & ~pin & _G["priced"][ridx]
        rest = isadj & ~cut & ~price & ~pin
        # storage and pond balances cut at the window START close on the window END (no free opening energy)
        wrap = _wrap_rows(sub, cut & (hi[ridx] == w0) | (cut & cyc & (w0 == 0)), w0, w1, vph)
        if wrap is not None:
            W, who = wrap
            Aw = (Aw + W).tocsr()
            cut[who] = False
        free = cut | price
        rl[free], ru[free] = -INF, INF
        if rest.any():
            if _G["xref"] is not None:
                xref = _G["xref"].copy()
                xref[cw] = 0.0
                out = np.asarray(sub @ xref).ravel()
                rl[rest] -= np.where(np.abs(rl[rest]) < INF, out[rest], 0)
                ru[rest] -= np.where(np.abs(ru[rest]) < INF, out[rest], 0)
            else:
                share = np.diff(Aw.tocsr().indptr) / np.maximum(np.diff(sub.indptr), 1)
                rl[rest] = np.where(np.abs(rl[rest]) < INF, rl[rest] * share[rest], rl[rest])
                ru[rest] = np.where(np.abs(ru[rest]) < INF, ru[rest] * share[rest], ru[rest])
            # never ask a window for more or less than its own bounds can deliver
            R = Aw.tocsr()[np.flatnonzero(rest)]
            pos, neg = R.maximum(0), R.minimum(0)
            l0, u0 = np.maximum(lp["lb"][cw], -1e9), np.minimum(lp["ub"][cw], 1e9)
            ru[rest] = np.maximum(ru[rest], pos @ l0 + neg @ u0 + 1e-6)
            rl[rest] = np.minimum(rl[rest], pos @ u0 + neg @ l0 - 1e-6)
            # a part-month has no energy floor of its own: jointly with min flows and envelopes it can be infeasible
            part = np.zeros(rest.size, bool)
            part[rest] = ru[rest] < INF
            rl[part] = -INF
    h = new_highs()
    load(h, Aw, lp["c"][cw], lbw, ubw, rl, ru)
    t1 = time.perf_counter()
    res = []
    for c in passes:
        cc = _G["costs"][c][cw].copy()
        yb = _G["yb"]
        if isadj.any():
            pr = np.flatnonzero(isadj & _G["priced"][ridx])
            if pr.size:
                cc -= np.asarray(Aw[pr].T @ yb[ridx[pr]]).ravel()
        h.changeColsCost(cc.size, np.arange(cc.size, dtype=np.int32), cc)
        t2 = time.process_time()
        h.run()
        if _G["pin"] and h.getModelStatus() == highspy.HighsModelStatus.kInfeasible:  # drop the end pin
            j = (w1 - 1 - w0) * vph + np.flatnonzero(_levels(lp["lay"], vph))
            h.changeColsBounds(j.size, j.astype(np.int32), lp["lb"][cw][j], lp["ub"][cw][j])
            h.run()
        t2 = time.process_time() - t2
        r = read(h)
        r["t_run"] = t2  # CPU seconds: the box is shared
        keep = (lo[ridx] >= c0) & (lo[ridx] < c1) | ((hi[ridx] >= c0) & (hi[ridx] < c1) & (hi[ridx] - lo[ridx] <= 1))
        res.append(dict(cs=r["cs"][(c0 - w0) * vph:(c1 - w0) * vph], x=r["x"][(c0 - w0) * vph:(c1 - w0) * vph],
                        rid=ridx, keep=keep, rs=r["rs"], y=r["y"], it=r["it"], status=r["status"], t_run=r["t_run"]))
    import resource
    return k, res, dict(t_build=t1 - t0, t_all=time.perf_counter() - t0,
                        rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1048576)


_G = {}


def solve_split(lp, cuts, ov, nproc, costs=None, xref=None, yb=None, priced=None, pin=False):
    """Solve windows [cut-ov, cut+ov] in parallel, keep each core, stitch x, y and basis for each cost."""
    import multiprocessing as mp

    T, vph = lp["T"], lp["vph"]
    m = lp["A"].shape[0]
    lo, hi = row_hours(lp)
    # daily pins: many two-entry rows tying SOC[24d] to SOC[0]
    nn = np.diff(lp["A"].indptr)
    daily = bool(((nn == 2) & (lo == 0) & (hi > 0) & (hi % 24 == 0)).sum() > 10)
    _G.update(pin=pin, daily=daily, lp=lp, rows=(lo, hi), costs=costs or [lp["c"]], xref=xref,
              yb=np.zeros(m) if yb is None else yb, priced=np.zeros(m, bool) if priced is None else priced)
    jobs = [(k, max(0, a - ov), min(T, b + ov), a, b, list(range(len(_G["costs"]))))
            for k, (a, b) in enumerate(zip(cuts[:-1], cuts[1:]))]
    jobs.sort(key=lambda j: -(j[2] - j[1]))
    t0 = time.perf_counter()
    if nproc > 1:
        with mp.get_context("fork").Pool(nproc, maxtasksperchild=1) as p:
            out = p.map(_child, jobs, chunksize=1)
    else:
        out = [_child(j) for j in jobs]
    wall = time.perf_counter() - t0
    sols = []
    core_of = np.searchsorted(np.asarray(cuts), hi, side="right") - 1  # row belongs to block of its last hour
    core_of[(lo == 0) & (hi == T - 1) & (np.diff(lp["A"].indptr) <= 6)] = 0  # cyclic close: written at hour 0
    for p in range(len(_G["costs"])):
        x, y = np.zeros(T * vph), np.zeros(m)
        cs, rs = np.ones(T * vph, np.int8), np.ones(m, np.int8)
        for k, res, _ in out:
            r = res[p]
            a, b = cuts[k] * vph, cuts[k + 1] * vph
            x[a:b], cs[a:b] = r["x"], r["cs"]
            mine = core_of[r["rid"]] == k
            y[r["rid"][mine]], rs[r["rid"][mine]] = r["y"][mine], r["rs"][mine]
        sols.append(dict(x=x, y=y, cs=cs, rs=rs, it=[r[p]["it"] for _, r, _ in out],
                         t_run=[r[p]["t_run"] for _, r, _ in out], status={r[p]["status"] for _, r, _ in out}))
    return sols, dict(wall=wall, blocks={k: d for k, _, d in out})


def round2_ref(lp, s, cuts):
    """Round-1 point as the reference for round 2; one common day-start level per unit where the LP has one."""
    x = s["x"].copy()
    if _G["daily"]:
        lay, vph, T = lp["lay"], lp["vph"], lp["T"]
        q = slice(lay._soc_off, lay._flow_off)
        X, U, B = x.reshape(T, vph), lp["ub"].reshape(T, vph), lp["lb"].reshape(T, vph)
        old = X[::24, q].copy()
        new = np.clip(old.mean(0), B[::24, q].max(0), U[::24, q].min(0))
        X[::24, q] = new
        for c in [*cuts[1:-1], T]:  # move the last hour of each block with its own day-start level
            X[c - 1, q] = np.clip(X[c - 1, q] + new - old[(c - 1) // 24], B[c - 1, q], U[c - 1, q])
    return x


def compare(lp, a, b, co2=None, top=False):
    """Differences of solution b against a: objective, prices, dispatch, CO2."""
    nz, T, vph = lp["nz"], lp["T"], lp["vph"]
    ng = lp["lay"].n_gen
    pa, pb = a["y"][: nz * T], b["y"][: nz * T]
    ga = a["x"].reshape(T, vph)[:, :ng]
    gb = b["x"].reshape(T, vph)[:, :ng]
    c = lp["c"]
    o = dict(dobj_rel=(c @ b["x"] - c @ a["x"]) / abs(c @ a["x"]), dprice_mean=float(pb.mean() - pa.mean()),
             price_mae=float(np.abs(pa - pb).mean()), price_max=float(np.abs(pa - pb).max()),
             zh_moved=float((np.abs(pa - pb) > 0.01).mean()), reshuffle=float(np.abs(ga - gb).sum() / 2 / ga.sum()))
    load = np.maximum(lp["rl"][: nz * T], 0)  # energy-balance right-hand side = demand
    o["loadwtd_mae"] = float((np.abs(pa - pb) * load).sum() / load.sum())
    if co2 is not None:
        ea, eb = float((ga @ co2).sum()), float((gb @ co2).sum())
        o.update(co2_mt=ea / 1e6, dco2_rel=(eb - ea) / ea)
    return o


def get(path, which="p0"):
    """Load a capture and build the LP of one pass; also return CO2 rates."""
    cap = pickle.load(open(path, "rb"))
    lp = build(cap[which])
    f = cap[which]["fleet"]
    rate = np.asarray(getattr(f, "emission_rate", np.zeros(f.n_gen)), float)
    hr = np.asarray(getattr(f, "heat_rate", np.ones(f.n_gen)), float)
    return lp, rate if rate.ndim == 1 else rate.mean(1), cap, hr
