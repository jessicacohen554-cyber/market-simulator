"""L4: annual energy identity of the committed keepers: generation - demand - storage losses should be 0 because EIA-930 demand
already contains losses. A positive residual is the network loss generated a second time (*_zonal_loss_surface keepers)."""
import glob, pandas as pd
for i, b in (("PJM","closeout_pjm_nuc_full_span"),("CAISO","closeout_caiso_w1_a2_span"),("NYISO","w0_nyiso_span"),("ERCOT","closeout_ercot_l1_span"),("MISO","closeout_miso_nuc_span"),("NEISO","w0_neiso_span"),("SPP","closeout_spp_nuc_span")):
    for y in (2023, 2024, 2025):
        h = f"results/calibration/{b}/hourly/"
        s, c, t = (pd.read_parquet(f"{h}{n}_{y}.parquet") for n in ("system", "class_hourly", "storage"))
        g, d = c.mw.sum()/1e6, s.demand.sum()/1e6; l = (t.charge_mw.astype(float).sum()-t.discharge_mw.astype(float).sum())/1e6
        r = g + s.slack.sum()/1e6 - s.dump.sum()/1e6 - d - l
        print(f"{i:6s}{y} generation {g:7.2f}  demand {d:7.2f}  storage loss {l:5.2f}  residual {r:+6.2f} TWh ({100*r/d:+.2f}%)")
