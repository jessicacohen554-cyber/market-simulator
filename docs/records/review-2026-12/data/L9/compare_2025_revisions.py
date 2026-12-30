"""L9: compare freshly downloaded 2025 releases with the copies on disk. Read-only on data/raw.

Usage: python compare_2025_revisions.py <download-dir>   (expects the EIA-930 balance CSVs, f923_2026.zip)
"""
import sys, zipfile, io
from pathlib import Path
import pandas as pd

D = Path(sys.argv[1]); RAW = Path(__file__).resolve().parents[5] / "data/raw"
BAS = ["ERCO", "PJM", "CISO", "NYIS", "ISNE", "MISO", "SWPP", "SOCO", "BPAT"]

def norm(df):
    """Lower-case string columns and return a frame with stripped names."""
    df = df.copy(); df.columns = [c.strip() for c in df.columns]; return df

for h in ("Jan_Jun", "Jul_Dec"):
    new = norm(pd.read_csv(D / f"EIA930_BALANCE_2025_{h}.csv", thousands=",", low_memory=False))
    old = norm(pd.read_parquet(RAW / f"eia-930/EIA930_BALANCE_2025_{h}.parquet"))
    same = [c for c in new.columns if c in old.columns]
    print(h, "rows new/old", len(new), len(old), "| cols new-only", [c for c in new.columns if c not in old.columns][:6])
    for c in [c for c in same if "(MW)" in c and ("Adjusted" in c or c in ("Demand (MW)", "Net Generation (MW)"))]:
        n = pd.to_numeric(new[c].astype(str).str.replace(",", ""), errors="coerce").groupby(new["Balancing Authority"]).sum() / 1e6
        o = pd.to_numeric(old[c].astype(str).str.replace(",", ""), errors="coerce").groupby(old["Balancing Authority"]).sum() / 1e6
        d = (n - o).reindex(BAS).round(3)
        if (d.abs() > 0.02).any(): print("  TWh delta", c, d[d.abs() > 0.02].to_dict())
for h in ("Jan_Jun", "Jul_Dec"):
    n = norm(pd.read_csv(D / f"EIA930_BALANCE_2026_{h}.csv", thousands=",", low_memory=False, usecols=lambda c: c.strip() in ("Balancing Authority", "UTC Time at End of Hour", "Demand (MW)", "Demand (MW) (Adjusted)")))
    n["t"] = pd.to_datetime(n["UTC Time at End of Hour"], format="%m/%d/%Y %I:%M:%S %p")
    v = n[n["Demand (MW)"].notna()]
    print("2026", h, "last hour with demand by BA", v[v["Balancing Authority"].isin(BAS)].groupby("Balancing Authority")["t"].max().astype(str).to_dict(), "rows", len(n))
