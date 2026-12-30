"""L9 zero-LP counterfactual: score 2025 C1/C2 with the EIA-923 completeness skip removed.

Read-only. Empties the scorer's in-memory completeness map (2025 then gates like any final year);
writes nothing. This is NOT an adopted score: the skip is part of the frozen rubric (rule 37).
"""
import json, sys
from pathlib import Path
R = Path(__file__).resolve().parents[5]
sys.path[:0] = [str(R), str(R / "scripts"), str(R / "src")]
import scripts.calibration_verdict as cv

def recs(v):
    """Return {(criterion, key): (status, magnitude)} for the 2025 C1/C2 records."""
    return {(c, r["key"]): (r["status"], str(r.get("magnitude"))[:40])
            for c in ("fuelmix", "sysvol") for r in v["criteria"][c]["records"] if str(r.get("year")) == "2025"}

real = cv._completeness_map
for iso in "ERCOT PJM CAISO NYISO NEISO MISO SPP SOCO NWPP".split():
    run = json.loads((R / f"frontend/data/backcast/keepers/{iso}.json").read_text())["keeper"]
    cv._completeness_map = real; a = cv.determine(run)
    cv._completeness_map = lambda: {}; b = cv.determine(run)
    A, B = recs(a), recs(b)
    print(f"## {iso} {a['determination']} -> {b['determination']}")
    for k in B:
        if A.get(k, ("-",))[0] != B[k][0]: print("  ", k, A.get(k, ("-",))[0], "->", *B[k])
