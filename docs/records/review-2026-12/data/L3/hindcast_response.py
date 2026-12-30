"""Hindcast and forecast-REF CO2 against the per-region eGRID benchmark (committed files only, no solve)."""
import csv, glob, gzip, json, re

HC = {"CAISO": "caiso-2021-2025-realized-t1h-d46-2026-09-03",
      "ERCOT": "ercot-2021-2025-realized-t1h-d46-2026-09-03",
      "MISO": "miso-2021-2025-realized-t1h-d53-sectorgate-2026-09-05",
      "NEISO": "neiso-2021-2025-realized-t1h-d46-2026-09-03",
      "NYISO": "nyiso-2021-2025-realized-t1h-d52-devintage-2026-09-04",
      "PJM": "pjm-2021-2025-realized-t1h-d84arm-2026-09-07",
      "SPP": "spp-2021-2025-realized-t1h-spp60-2026-09-07"}
ref = {(r["iso"], int(r["year"])): float(r["emissions_mt"]) for r in csv.DictReader(open(
    "results/scn-campaign-load-2026-09-06/_rollup/campaign_emissions_by_iso.csv")) if r["case"] == "REF"}
print("iso  | model 23/24/25 | eGRID bench 23/24/25 | err % | d24->25 model vs actual Mt | fcst REF 2026/2030")
for iso, f in HC.items():
    txt = open(f"docs/hindcast-reports/{f}.md").read()
    m = {int(y): float(v) for y, v in re.findall(r"^\| (202[345]) \| ([\d.]+) \|", txt, re.M)}
    a = {y: json.load(gzip.open(f"frontend/data/backcast/bench/{iso}/{y}.json.gz"))["bench"]["co2"]["egrid"] for y in m}
    print(iso, [m[y] for y in m], [round(a[y], 1) for y in m], [round(100 * (m[y] / a[y] - 1), 1) for y in m],
          round(m[2025] - m[2024], 1), round(a[2025] - a[2024], 1), ref.get((iso, 2026)), ref.get((iso, 2030)))
