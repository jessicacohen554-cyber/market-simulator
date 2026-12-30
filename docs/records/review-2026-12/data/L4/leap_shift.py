"""L4: size the leap-year day shift. Model clock drops Feb 29; several builders use a plain date_range."""
import sys; sys.path[:0]=["src","."]
import numpy as np, pandas as pd
from market_sim.model.reserves.spec import nyiso_onpeak_mask
from market_sim.data.fuel import HENRY_HUB_DAILY_PATH
from market_sim.data.fleet import offer_surfaces as o
Y, H = 2024, 8760
i = pd.date_range(f"{Y}-01-01", periods=H+24, freq="h"); true = i[~((i.month==2)&(i.day==29))][:H]
used = pd.date_range(f"{Y}-01-01", periods=H, freq="h")
print("hours whose date differs:", int((true!=used).sum()))
hh = pd.read_csv(HENRY_HUB_DAILY_PATH, parse_dates=["date"]).set_index("date").iloc[:,0].sort_index()
d = hh.reindex(pd.date_range(hh.index.min(), hh.index.max()+pd.Timedelta(days=14))).ffill()
a, b = d.reindex(used.normalize()).to_numpy(), d.reindex(true.normalize()).to_numpy()
e = a-b; print("HH $/MMBtu error, hours after Feb: mean abs %.3f, p95 %.3f, max %.2f; share of days wrong by >5%%: %.0f%%" % (np.abs(e[1416:]).mean(), np.quantile(np.abs(e[1416:]),.95), np.abs(e).max(), 100*(np.abs(e[1416:]/b[1416:])>.05).mean()))
m = nyiso_onpeak_mask(Y, H); t = (true.hour>=7)&(true.hour<=22)&(true.dayofweek<5)
u = (used.hour>=7)&(used.hour<=22)&(used.dayofweek<5)
print("NYISO on-peak hours mislabelled (holidays aside):", int((t!=u).sum()), "of", H)
