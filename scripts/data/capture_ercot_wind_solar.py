#!/usr/bin/env python3
"""Capture ERCOT's hourly wind and solar potential before it leaves the free listing.

ERCOT's public MIS listing keeps the four hourly wind/solar production reports
for about 7 days, and no key-free archive exists. Each hourly file carries the
48 hours before its publication (actual output and system-wide HSL, the
uncurtailed potential) plus a 7-day forecast, so the last file of every day
gives each hour twice, and one run recovers roughly the last 9 days.

This script saves, byte for byte, the last file ERCOT published each day (and
the newest file) for each report into
``data/raw/ercot-hsl/np6-capture/<publish year>/``. It is safe to re-run: files
already on disk are skipped and nothing is overwritten or deleted. It then
checks the hours those files cover and lists any gap. The folder is separate
from ``np6/`` so ``build_ercot_hsl.py`` does not read it yet.

Report ids are the ones ERCOT puts in its own file names (see ``np6/2023``).

Usage: ``python3 scripts/data/capture_ercot_wind_solar.py [--check-only]``
Exit code: 0 no gaps; 1 a download failed or an hour is missing.
"""

from __future__ import annotations

import argparse
import csv
import io
import json
import sys
import time
import urllib.request
import zipfile
from datetime import datetime, timedelta
from pathlib import Path

OUT = Path(__file__).resolve().parents[2] / "data/raw/ercot-hsl/np6-capture"
LIST_URL = "https://www.ercot.com/misapp/servlets/IceDocListJsonWS?reportTypeId="
FILE_URL = "https://www.ercot.com/misdownload/servlets/mirDownload?doclookupId="
REPORTS = {
    13028: "NP4-732-CD wind, by load zone",
    13483: "NP4-737-CD solar, system",
    14787: "NP4-742-CD wind, by region",
    21809: "NP4-745-CD solar, by region",
}


def fetch_bytes(url: str, tries: int = 4) -> bytes:
    """Return the body at *url*, retrying with a growing pause."""
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(5 * 2**attempt)
    raise AssertionError("unreachable")


def pick_daily_docs(docs: list[dict]) -> list[dict]:
    """Return the last CSV document published on each date."""
    last: dict[str, dict] = {}
    for doc in sorted(docs, key=lambda d: d["PublishDate"]):
        if doc["ConstructedName"].endswith("_csv.zip"):
            last[doc["PublishDate"][:10]] = doc
    return list(last.values())


def capture_report(report_id: int) -> int:
    """Download the missing daily files of one report; return how many were new."""
    listing = json.loads(fetch_bytes(LIST_URL + str(report_id)))
    docs = [
        d["Document"] for d in listing["ListDocsByRptTypeRes"].get("DocumentList") or []
    ]
    picks = pick_daily_docs(docs)
    if not picks:
        raise RuntimeError(f"report {report_id}: ERCOT listed no CSV files")
    new = 0
    for doc in picks:
        path = OUT / doc["PublishDate"][:4] / doc["ConstructedName"]
        if path.exists():
            continue
        body = fetch_bytes(FILE_URL + doc["DocID"])
        if zipfile.ZipFile(io.BytesIO(body)).testzip() is not None:
            raise RuntimeError(f"{path.name}: damaged zip")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
        new += 1
    return new


def covered_hours(report_id: int) -> set[datetime]:
    """Return the hour-beginning stamps with an actual output value on disk."""
    hours: set[datetime] = set()
    for path in OUT.glob(f"*/cdr.{report_id:08d}.*.zip"):
        with zipfile.ZipFile(path) as archive:
            text = archive.read(archive.namelist()[0]).decode("utf-8-sig")
        for row in csv.DictReader(io.StringIO(text)):
            if row["SYSTEM_WIDE_GEN"].strip():
                day = datetime.strptime(row["DELIVERY_DATE"], "%m/%d/%Y")
                hours.add(day + timedelta(hours=int(row["HOUR_ENDING"]) - 1))
    return hours


def missing_hours(hours: set[datetime]) -> list[datetime]:
    """Return absent hours between the first and last covered hour.

    The hour ending 03:00 on the March clock change does not exist and is not
    counted as a gap.
    """
    if not hours:
        return []
    out, stamp, end = [], min(hours), max(hours)
    while stamp < end:
        spring = stamp.month == 3 and stamp.weekday() == 6 and 8 <= stamp.day <= 14
        if stamp not in hours and not (spring and stamp.hour == 2):
            out.append(stamp)
        stamp += timedelta(hours=1)
    return out


def main(argv: list[str] | None = None) -> int:
    """Capture every report, print the coverage of each, and return an exit code."""
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument(
        "--check-only", action="store_true", help="report coverage, download nothing"
    )
    args = parser.parse_args(argv)
    ok = True
    for report_id, label in REPORTS.items():
        new = 0
        if not args.check_only:
            try:
                new = capture_report(report_id)
            except (
                OSError,
                RuntimeError,
                KeyError,
                ValueError,
                zipfile.BadZipFile,
            ) as e:
                print(f"FAILED {label}: {e}")
                ok = False
        hours = covered_hours(report_id)
        gaps = missing_hours(hours)
        ok = ok and bool(hours) and not gaps
        span = f"{min(hours)} to {max(hours)}" if hours else "nothing on disk"
        print(f"{label}: {new} new files; {span}; {len(gaps)} missing hours")
        if gaps:
            print(f"  first missing: {gaps[0]}; last missing: {gaps[-1]}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
