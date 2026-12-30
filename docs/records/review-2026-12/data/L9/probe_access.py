"""L9 access probe: one tiny streamed GET per source; nothing is written to data/raw.

Usage: python probe_access.py [name-substring] > probe_results.tsv
Reads at most 4 kB of each body. Sends only a generic client name.
"""
import io, sys, time, requests

UA = "python-data-fetch/1.0"
E = "https://www.eia.gov"
N = "http://mis.nyiso.com/public/csv"
M = "https://docs.misoenergy.org/marketreports"
Z = "https://portal.spp.org/file-browser-api/download"
P = {
 # EIA files
 "eia930 6mo balance 2026H1": f"{E}/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2026_Jan_Jun.csv",
 "eia930 6mo balance 2026H2": f"{E}/electricity/gridmonitor/sixMonthFiles/EIA930_BALANCE_2026_Jul_Dec.csv",
 "eia930 6mo interchange 2026H2": f"{E}/electricity/gridmonitor/sixMonthFiles/EIA930_INTERCHANGE_2026_Jul_Dec.csv",
 "eia930 6mo subregion 2026H2": f"{E}/electricity/gridmonitor/sixMonthFiles/EIA930_SUBREGION_2026_Jul_Dec.csv",
 "eia923 2025": f"{E}/electricity/data/eia923/xls/f923_2025.zip",
 "eia923 2026": f"{E}/electricity/data/eia923/xls/f923_2026.zip",
 "eia860 2025": f"{E}/electricity/data/eia860/xls/eia8602025.zip",
 "eia860m nov2026": f"{E}/electricity/data/eia860m/xls/november_generator2026.xlsx",
 "eia860m oct2026": f"{E}/electricity/data/eia860m/xls/october_generator2026.xlsx",
 "eia860m sep2026": f"{E}/electricity/data/eia860m/xls/september_generator2026.xlsx",
 "eia861 2025": f"{E}/electricity/data/eia861/zip/f8612025.zip",
 "eia henry hub daily xls": f"{E}/dnav/ng/hist_xls/RNGWHHDd.xls",
 "eia delivered gas TX xls": f"{E}/dnav/ng/hist_xls/N3045TX3m.xls",
 "eia NYH ULSD daily xls": f"{E}/dnav/pet/hist_xls/EER_EPD2DXL0_PF4_Y35NY_DPGd.xls",
 "eia NGWU archive": f"{E}/naturalgas/weekly/archivenew_ngwu/2026/12_17/",
 "eia coal annual report": f"{E}/coal/annual/",
 "eia coal markets weekly": f"{E}/coal/markets/",
 "eia ICE wholesale 2026": f"{E}/electricity/wholesale/xls/ice_electric-2026.xlsx",
 "eia NE dashboard pdf": f"{E}/dashboard/new-england-energy-api/archives/202612/20261215_new_england_dashboard.pdf",
 "eia api v2 (no key)": "https://api.eia.gov/v2/natural-gas/pri/sum/",
 "eia AEO2026 page": f"{E}/outlooks/aeo/",
 # EPA
 "campd bulk TX 2026Q2": "https://api.epa.gov/easey/bulk-files/emissions/hourly/state/emissions-hourly-2026-tx.csv",
 "campd bulk TX Q3": "https://api.epa.gov/easey/bulk-files/emissions/hourly/quarter/emissions-hourly-2026-q3.csv",
 "campd facilities api DEMO_KEY": "https://api.epa.gov/easey/facilities-mgmt/facilities/attributes?year=2026&stateCode=DE&page=1&perPage=1&api_key=DEMO_KEY",
 "egrid page": "https://www.epa.gov/egrid/download-data",
 "epa NEEDS": "https://www.epa.gov/power-sector-modeling/national-electric-energy-data-system-needs",
 # ERCOT
 "ercot icedoc DAM SPP": "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13060",
 "ercot icedoc RTM SPP": "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13061",
 "ercot icedoc 60d SCED": "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13052",
 "ercot icedoc 60d DAM": "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId=13051",
 "ercot native load 2026": "https://www.ercot.com/files/docs/2026/02/10/Native_Load_2026.zip",
 "ercot load page": "https://www.ercot.com/gridinfo/load/load_hist",
 # CAISO
 "caiso oasis DAM LMP dec2026": "https://oasis.caiso.com/oasisapi/SingleZip?resultformat=6&queryname=PRC_LMP&version=12&market_run_id=DAM&startdatetime=20261215T08:00-0000&enddatetime=20261216T08:00-0000&node=TH_NP15_GEN-APND",
 "caiso outlook fuelsource": "https://www.caiso.com/outlook/history/20261215/fuelsource.csv",
 "caiso prior-trade-date outages": "https://www.caiso.com/documents/curtailed-non-operational-generator-prior-trade-date-report-20261215.xlsx",
 # NYISO
 "nyiso DAM LBMP nov": f"{N}/damlbmp/20261101damlbmp_zone_csv.zip",
 "nyiso DAM LBMP dec": f"{N}/damlbmp/20261201damlbmp_zone_csv.zip",
 "nyiso RT LBMP nov": f"{N}/realtime/20261101realtime_zone_csv.zip",
 "nyiso pal load nov": f"{N}/pal/20261101pal_csv.zip",
 "nyiso fuelmix nov": f"{N}/rtfuelmix/20261101rtfuelmix_csv.zip",
 "nyiso DA AS nov": f"{N}/damasp/20261101damasp_csv.zip",
 "nyiso interface flows nov": f"{N}/ExternalLimitsFlows/20261101ExternalLimitsFlows_csv.zip",
 "nyiso genbids aug": "https://mis.nyiso.com/public/csv/biddata/20260801biddata_genbids_csv.zip",
 # MISO
 "miso da expost lmp": f"{M}/20261215_da_expost_lmp.csv",
 "miso rt final lmp": f"{M}/20261215_rt_lmp_final.csv",
 "miso asm rtmcp": f"{M}/20261215_asm_rtmcp_final.csv",
 "miso mom outages": f"{M}/20261215_mom.xlsx",
 "miso sr_gfm genmix": f"{M}/20261215_sr_gfm.xlsx",
 "miso rf_al load": f"{M}/20261215_rf_al.xls",
 "miso da offers": f"{M}/20260915_da_co.zip",
 "miso apim pricing (no key)": "https://apim.misoenergy.org/pricing/v1/day-ahead/2026-12-15/lmp-expost",
 # SPP
 "spp DA LMP": f"{Z}/da-lmp-by-location?path=/2026/12/By_Day/DA-LMP-SL-202612150100.csv",
 "spp genmix": f"{Z}/generation-mix-historical?path=/GenMix_2026.csv",
 "spp hourly load": f"{Z}/hourly-load?path=/2026/12/HOURLY_LOAD-20261215.csv",
 "spp OR MCP": f"{Z}/operating-reserves?path=%2F2026%2F2026.zip",
 "spp outage capacity": f"{Z}/capacity-of-generation-on-outage?path=%2F2026%2F12%2FCapacity-Gen-Outage-2026121508.csv",
 # ISO-NE
 "isone RT LMP static": "https://www.iso-ne.com/static-transform/csv/histRpts/rt-lmp/lmp_rt_final_20261215.csv",
 "isone DA LMP static": "https://www.iso-ne.com/static-transform/csv/histRpts/da-lmp/WW_DALMP_ISO_20261215.csv",
 "isone SMD hourly 2026": "https://www.iso-ne.com/static-assets/documents/100032/2026_smd_hourly.xlsx",
 "isone morning report": "https://www.iso-ne.com/transform/csv/morningreport?start=20261215&end=20261215",
 "isonewswire gas index": "https://isonewswire.com/wp-json/wp/v2/posts?per_page=1",
 # PJM (no key here; keyed test is separate)
 "pjm dataminer settings": "https://dataminer2.pjm.com/config/settings.json",
 "pjm marginal fuel": "https://www.monitoringanalytics.com/data/marginal_fuel.shtml",
 "pjm.com page": "https://www.pjm.com/markets-and-operations/rpm",
 # NWPP / SOCO
 "bpa paths": "https://transmission.bpa.gov/Business/Operations/Paths/",
 "crohms": "https://public.crohms.org/dd/common/web_service/webexec/getjson?query=%5B%22GCL.Flow-Out.Ave.1Hour.1Hour.CBT-REV%22%5D&startdate=12/14/2026&enddate=12/15/2026",
 "weim ELAP oasis": "https://oasis.caiso.com/oasisapi/SingleZip?resultformat=6&queryname=PRC_INTVL_LMP&version=3&market_run_id=RTM&startdatetime=20261215T08:00-0000&enddatetime=20261215T09:00-0000&node=ELAP_BPAT-APND",
 "soco energy auction": "https://www.southerngeneration.com/auctionpub/index.html",
 "seem": "https://southeastenergymarket.com/",
 "ferc714": "https://www.ferc.gov/industries-data/electric/general-information/electric-industry-forms/form-no-714-annual-electric/data",
 "zenodo pudl": "https://zenodo.org/api/records/?q=ferc714&size=1",
 # carbon
 "rggi auctions": "https://www.rggi.org/auctions/auction-results/prices-volumes",
 "carb auction": "https://ww2.arb.ca.gov/our-work/programs/cap-and-trade-program/auction-information/auction-notices-and-reports",
 "wa ecology auction": "https://ecology.wa.gov/air-climate/climate-commitment-act/auctions",
 # misc
 "nrc reactor status 2026": "https://www.nrc.gov/reading-rm/doc-collections/event-status/reactor-status/2026/2026PowerStatus.txt",
 "noaa ghcn": "https://www.ncei.noaa.gov/data/global-historical-climatology-network-daily/access/USW00012960.csv",
 "nasa power": "https://power.larc.nasa.gov/api/temporal/hourly/point?parameters=WS50M&community=RE&longitude=-100&latitude=32&start=20261201&end=20261201&format=CSV",
 "nrel atb s3 2025": "https://oedi-data-lake.s3.amazonaws.com/?list-type=2&prefix=ATB/electricity/csv/&delimiter=/",
 "bls ppi": "https://api.bls.gov/publicAPI/v2/timeseries/data/WPU051",
 "lbnl queue / none": "https://emp.lbl.gov/queues",
 "ieso": "https://reports-public.ieso.ca/public/",
 "boc fx": "https://www.bankofcanada.ca/valet/observations/FXUSDCAD/csv?recent=1",
 "stb ep724": "https://www.stb.gov/reports-data/rail-service-data/",
 "socalgas envoy": "https://www.socalgas-envoy.com/",
}
def probe(url):
    """Return (status, type, length, last-modified, first bytes) for one URL."""
    try:
        with requests.get(url, headers={"User-Agent": UA}, stream=True, timeout=60) as r:
            head = next(r.iter_content(4096), b"")
            return r.status_code, r.headers.get("content-type", "")[:40], r.headers.get("content-length", ""), \
                r.headers.get("last-modified", ""), head[:140].decode("latin1").replace("\n", "|").replace("\r", "").replace("\t", " ")
    except Exception as exc:  # report, never retry around a block
        return "ERR", type(exc).__name__, "", "", str(exc)[:140]

if __name__ == "__main__":
    f = sys.argv[1] if len(sys.argv) > 1 else ""
    print("name\tstatus\ttype\tbytes\tlast_modified\thead\turl")
    for k, u in P.items():
        if f in k:
            print(k, *probe(u), u, sep="\t", flush=True); time.sleep(0.5)
