"""L2: list the time-coupling inputs that reached the LP of each captured pass (from the kwargs, no solve)."""

import pickle
import sys

import numpy as np

sys.path[:0] = ["/home/user/market-simulator/src"]
KEYS = ["storage_power_cap", "storage_daily_cycle_hours", "storage_alloc_da_frac", "hydro_monthly_energy", "hydro_monthly_min",
        "hydro_period_hours", "hydro_cascade", "oil_monthly_budget", "coal_monthly_budget", "coal_plant_budget", "coal_plant_floor",
        "ramp_gen_idx", "import_node_monthly_lo", "import_link_band", "mass_cap_coeffs", "rps_target", "rps_region_zone_mask",
        "clean_region_zone_mask", "posture_gen_idx", "reserve_posture_pools", "reserve_storage_duration_h", "storage_soc_min",
        "hydro_envelope_mw", "interface_groups", "local_capacity_specs", "reserve_requirement", "reserve_pergen_gen_idx"]
for p in sys.argv[1:]:
    c = pickle.load(open(p, "rb"))
    k = c["p0"]["kw"]
    print("==", c["iso"], c["year"], "n_gen", c["p0"]["fleet"].n_gen, "zones", c["p0"]["demand"].shape[0])
    for x in KEYS:
        v = k.get(x)
        if v is None or (hasattr(v, "__len__") and len(v) == 0):
            continue
        try:
            print("   ", x, v if np.isscalar(v) else (np.asarray(v).shape if not isinstance(v, (list, tuple)) else f"list {len(v)}"))
        except Exception:
            print("   ", x, type(v).__name__)
    if k.get("storage_power_cap") is not None:
        P, E = np.asarray(k["storage_power_cap"]), np.asarray(k["storage_energy_cap"])
        P1, E1 = (P if P.ndim == 1 else P.max(1)), (E if E.ndim == 1 else E.max(1))
        print("    storage MW %.0f  hours %s" % (P1.sum(), np.round(np.unique(np.round(E1 / np.maximum(P1, 1e-9), 1)), 1)[:12]))
    if k.get("coal_plant_budget") is not None:
        mi = k.get("coal_plant_month_index")
        print("    coal_plant_month_index", None if mi is None else np.unique(np.asarray(mi)).tolist(), "rows", np.asarray(k["coal_plant_budget"]).shape)
