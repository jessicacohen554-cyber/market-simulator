"""L8 step 3: rebuild actual CO2 per ISO-year three ways from raw sources and compare with the stored benchmark.
 fuel  = EIA-923 total fuel burned (MMBtu) x EPA 40 CFR 98 Table C-1 factors, plants in the benchmark footprint
 cems  = EPA CAMPD measured stack CO2 (short tons -> t), same footprint (plants >= 25 MW only)
 egrid = eGRID PLCO2AN and unadjusted UNCO2 for the same plants, own vintage 2019-2024
Also writes plant-year actual net MWh / CO2 for the model comparison."""
import glob, gzip, json, sys
import pandas as pd
S = sys.argv[1]
EF = dict(BIT=93.28, SUB=97.17, LIG=97.72, ANT=103.69, RC=97.17, WC=93.28, SGC=93.28, SC=93.28, PC=102.41, NG=53.06, DFO=73.96, RFO=75.10,
          JF=72.22, KER=75.20, WO=74.00, PG=62.87, OG=59.00, BFG=274.32, TDF=85.97, SGP=59.0)
E = pd.read_csv("data/raw/eia-923-generation-fuel/eia923_generation_fuel_2019_2025.csv")
E["plant_id"] = pd.to_numeric(E.plant_id, errors="coerce"); E["year"] = E.year.astype(int)
for k in ["total_fuel_mmbtu", "elec_fuel_mmbtu", "net_generation_mwh"]: E[k] = pd.to_numeric(E[k], errors="coerce").fillna(0)
E["co2"] = E.total_fuel_mmbtu * E.fuel_type.map(EF).fillna(0) / 1e3          # t
E["co2_elec"] = E.elec_fuel_mmbtu * E.fuel_type.map(EF).fillna(0) / 1e3
CORE = set(EF) - {"OG", "BFG", "TDF", "SGP"}
E["foss"] = E.fuel_type.isin(CORE)
E["coal"] = E.fuel_type.isin({"BIT", "SUB", "LIG", "ANT", "RC", "WC", "SGC", "SC", "PC"})
P = E[E.foss].groupby(["year", "plant_id"]).agg(net=("net_generation_mwh", "sum"), co2=("co2", "sum"), co2_elec=("co2_elec", "sum")).reset_index()
c = pd.read_parquet(f"{S}/cems.parquet"); 
bio = c.primaryFuelInfo.fillna("").str.contains("Wood", case=False)
c = c[~bio].groupby(["year", "facilityId"]).agg(cems=("co2Mass", "sum"), cems_heat=("heatInput", "sum")).reset_index().rename(columns={"facilityId": "plant_id"}); c["plant_id"] = pd.to_numeric(c.plant_id); c["cems"] *= .90718474
import re
G = []
for y, f in {2019:"egrid2019_data.xlsx",2020:"eGRID2020_Data_v2.xlsx",2021:"eGRID2021_data.xlsx",2022:"egrid2022_data.xlsx",2023:"egrid2023_data_rev2.xlsx",2024:"egrid2024_data.xlsx"}.items():
    d = pd.read_excel("data/raw/fleet-egrid/" + f, sheet_name=f"PLNT{y%100}", skiprows=1, engine="calamine")
    d = d[["ORISPL", "BACODE", "PLFUELCT", "PLNGENAN", "PLCO2AN", "UNCO2"]].copy(); d["year"] = y; G.append(d)
G = pd.concat(G, ignore_index=True); G["plant_id"] = pd.to_numeric(G.ORISPL); G["egrid"] = pd.to_numeric(G.PLCO2AN, errors="coerce") * .90718474; G["egrid_un"] = pd.to_numeric(G.UNCO2, errors="coerce") * .90718474
G["fossil"] = G.PLFUELCT.isin(["COAL", "GAS", "OIL", "OFSL"]); G.drop(columns=["ORISPL"]).to_parquet(f"{S}/egrid.parquet")
F = pd.read_parquet(f"{S}/footprint.parquet")
A = F.merge(P, how="left").merge(c, how="left").merge(G[G.fossil][["year", "plant_id", "BACODE", "egrid", "egrid_un"]], how="left")
A.to_parquet(f"{S}/plant_actuals.parquet")
T = A.groupby(["iso", "year"])[["co2", "co2_elec", "cems", "egrid", "egrid_un"]].sum().div(1e6)
BA = {"ERCO": "ERCOT", "CISO": "CAISO", "PJM": "PJM", "MISO": "MISO", "NYIS": "NYISO", "ISNE": "NEISO", "SWPP": "SPP", "SOCO": "SOCO"}
g2 = G[G.fossil].assign(iso=G.BACODE.map(BA)).groupby(["iso", "year"]).egrid.sum().div(1e6).rename("egrid_BAcode")
T = T.join(g2)
rows = {}
for (i, y) in T.index:
    b = json.load(gzip.open(f"frontend/data/backcast/bench/{i}/{y}.json.gz"))["bench"]["co2"]; rows[i, y] = b["egrid"]
T.insert(0, "stored", pd.Series(rows)); T["stored/fuel-1 %"] = 100 * (T.stored / T.co2 - 1); T["cems/fuel-1 %"] = 100 * (T.cems / T.co2 - 1)
T = T.round(1); T.loc[(slice(None), 2025), ["egrid", "egrid_un", "egrid_BAcode"]] = float("nan")
T.to_csv("docs/records/review-2026-12/data/L8/co2_rebuild.csv"); print(T.to_string())
