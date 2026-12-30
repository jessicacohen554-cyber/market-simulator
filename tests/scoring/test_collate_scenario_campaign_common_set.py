"""The system-scope delta is computed on the COMMON ISO set (lane SCN-FIX1).

The defect these tests pin, routed by SCN-WS5A-LOAD
(``docs/records/forecast/STATUS-scn-ws5a-load-2026-09-06.md``, "Routed defect"):
``collate_scenario_campaign.build_delta_table`` computed the
``six-ISO modeled system`` delta as *(sum over the case's ISOs)* minus *(sum
over the reference case's ISOs)* with nothing restricting the two to the same
system. A case with a legitimately degenerate arm — PJM and NEISO ship
``LOAD-HI == LOAD-HI-ORGANIC`` byte-for-byte, so their ORGANIC arm is correctly
never solved — therefore differenced against a wider reference by exactly the
missing ISOs' levels.

:class:`TestCommonSetOnFixtures` runs a fabricated three-ISO campaign whose
case arm covers two, with every number hand-computed.
"""

from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path

import pandas as pd

from scripts import collate_scenario_campaign as C

YEARS = (2026, 2027)

# A three-ISO REF against a two-ISO case, shaped like the real defect: the
# naive difference is +5.0 and the common-set answer is +15.0, the error being
# exactly NEISO's REF level.
LEVELS: dict[str, dict[str, dict[int, float]]] = {
    "REF": {
        "ERCOT": {2026: 100.0, 2027: 105.0},
        "NYISO": {2026: 20.0, 2027: 21.0},
        "NEISO": {2026: 10.0, 2027: 11.0},
    },
    "CASE": {
        "ERCOT": {2026: 110.0, 2027: 118.0},
        "NYISO": {2026: 25.0, 2027: 27.0},
    },
}
COMMON = ("ERCOT", "NYISO")


def _write_campaign(root: Path, levels: dict[str, dict[str, dict[int, float]]]) -> None:
    """Write a ``<root>/<iso>/<case>/full_horizon_summary.json`` tree."""
    for case, by_iso in levels.items():
        for iso, by_year in by_iso.items():
            case_dir = root / iso.lower() / case
            case_dir.mkdir(parents=True)
            (case_dir / "full_horizon_summary.json").write_text(
                json.dumps(
                    {
                        "iso": iso,
                        "cache_key": f"{iso.lower()}_{case}",
                        "run_dir": None,
                        "trajectory": [
                            {"year": y, "co2_mt": mt} for y, mt in by_year.items()
                        ],
                    }
                )
            )


def _deltas(root: Path, reference_case: str = "REF") -> pd.DataFrame:
    """Run the collation in-process and return the delta table."""
    summaries = C.discover_summaries(root)
    iso_frame = C.build_iso_frame(summaries)
    system_frame = C.build_system_frame(iso_frame)
    return C.build_delta_table(iso_frame, system_frame, reference_case)


class TestCommonSetOnFixtures(unittest.TestCase):
    """Hand-computed: REF covers three ISOs, CASE covers two."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "campaign"
        _write_campaign(self.root, LEVELS)
        self.deltas = _deltas(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def _system(self, case: str, year: int) -> pd.Series:
        rows = self.deltas[
            (self.deltas["scope"] == C.SYSTEM_LABEL)
            & (self.deltas["case"] == case)
            & (self.deltas["year"] == year)
        ]
        self.assertEqual(len(rows), 1)
        return rows.iloc[0]

    def test_the_delta_is_the_hand_computed_common_set_answer(self):
        row = self._system("CASE", 2026)
        case_common = sum(LEVELS["CASE"][i][2026] for i in COMMON)  # 135.0
        ref_common = sum(LEVELS["REF"][i][2026] for i in COMMON)  # 120.0
        self.assertAlmostEqual(row["emissions_mt_delta"], 15.0, places=6)
        self.assertAlmostEqual(row["emissions_mt_delta"], case_common - ref_common)

    def test_the_naive_cross_system_difference_is_NOT_emitted(self):
        # What the pre-repair table produced: the case's own total minus the
        # reference's own total, over different systems.
        naive = sum(LEVELS["CASE"][i][2026] for i in LEVELS["CASE"]) - sum(
            LEVELS["REF"][i][2026] for i in LEVELS["REF"]
        )
        self.assertAlmostEqual(naive, 5.0, places=6)
        row = self._system("CASE", 2026)
        self.assertNotAlmostEqual(row["emissions_mt_delta"], naive, places=6)
        # The error the naive form carries is exactly the dropped ISO's level.
        self.assertAlmostEqual(
            row["emissions_mt_delta"] - naive, LEVELS["REF"]["NEISO"][2026], places=6
        )

    def test_the_row_is_labelled_with_the_intersection(self):
        row = self._system("CASE", 2026)
        self.assertEqual(row["delta_isos"], "ERCOT+NYISO")
        self.assertEqual(row["delta_n_isos"], 2)

    def test_a_strict_subset_says_so_in_its_own_column(self):
        row = self._system("CASE", 2026)
        self.assertNotEqual(row["delta_coverage"], C.COVERAGE_FULL)
        self.assertIn("COMMON-SET ONLY", row["delta_coverage"])
        self.assertIn("NEISO", row["delta_coverage"])
        self.assertIn("REF", row["delta_coverage"])

    def test_full_coverage_reads_full_and_differences_to_zero(self):
        row = self._system("REF", 2026)
        self.assertEqual(row["delta_coverage"], C.COVERAGE_FULL)
        self.assertEqual(row["delta_n_isos"], 3)
        self.assertAlmostEqual(row["emissions_mt_delta"], 0.0, places=6)

    def test_the_row_arithmetic_closes_within_the_row(self):
        # A reader who subtracts the two level columns must land on the delta.
        for _, row in self.deltas.iterrows():
            if math.isnan(row["emissions_mt_delta"]):
                continue
            self.assertAlmostEqual(
                row["emissions_mt"] - row["emissions_mt_ref"],
                row["emissions_mt_delta"],
                places=6,
                msg=f"{row['scope']} / {row['case']} / {row['year']}",
            )

    def test_the_system_delta_is_the_sum_of_the_common_isos_deltas(self):
        for year in YEARS:
            per_iso = self.deltas[
                (self.deltas["scope"].isin(COMMON))
                & (self.deltas["case"] == "CASE")
                & (self.deltas["year"] == year)
            ]["emissions_mt_delta"].sum()
            self.assertAlmostEqual(
                self._system("CASE", year)["emissions_mt_delta"], per_iso, places=6
            )

    def test_cumulative_runs_over_the_common_set_too(self):
        expected = sum(
            sum(LEVELS["CASE"][i][y] for i in COMMON)
            - sum(LEVELS["REF"][i][y] for i in COMMON)
            for y in YEARS
        )
        self.assertAlmostEqual(
            self._system("CASE", YEARS[-1])["cumulative_emissions_mt_delta"],
            expected,
            places=6,
        )

    def test_per_iso_rows_are_unaffected_and_carry_the_columns(self):
        ercot = self.deltas[
            (self.deltas["scope"] == "ERCOT")
            & (self.deltas["case"] == "CASE")
            & (self.deltas["year"] == 2026)
        ].iloc[0]
        self.assertAlmostEqual(ercot["emissions_mt_delta"], 10.0, places=6)
        self.assertEqual(ercot["delta_isos"], "ERCOT")
        self.assertEqual(ercot["delta_n_isos"], 1)
        self.assertEqual(ercot["delta_coverage"], C.COVERAGE_FULL)

    def test_an_iso_the_reference_lacks_gets_no_delta(self):
        neiso = self.deltas[self.deltas["scope"] == "NEISO"]
        # NEISO exists only in REF here, so it differences to zero against
        # itself and never against a case that does not carry it.
        self.assertEqual(set(neiso["case"]), {"REF"})

    def test_the_markdown_surfaces_the_coverage_columns(self):
        out_dir = self.root.parent / "rollup"
        C.main(
            [
                "--root",
                str(self.root),
                "--reference-case",
                "REF",
                "--out-dir",
                str(out_dir),
            ]
        )
        md = (out_dir / "campaign_report.md").read_text()
        self.assertIn("delta_isos", md)
        self.assertIn("delta_coverage", md)
        self.assertIn("COMMON-SET ONLY", md)


class TestNoCommonIso(unittest.TestCase):
    """No shared ISO at all must yield NaN, never a computable-looking zero."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name) / "campaign"
        _write_campaign(
            self.root,
            {
                "REF": {"ERCOT": {2026: 100.0}},
                "CASE": {"MISO": {2026: 300.0}},
            },
        )
        self.deltas = _deltas(self.root)

    def tearDown(self):
        self._tmp.cleanup()

    def test_disjoint_coverage_emits_nan_and_says_why(self):
        row = self.deltas[
            (self.deltas["scope"] == C.SYSTEM_LABEL) & (self.deltas["case"] == "CASE")
        ].iloc[0]
        self.assertTrue(math.isnan(row["emissions_mt_delta"]))
        self.assertTrue(math.isnan(row["emissions_mt"]))
        self.assertEqual(row["delta_n_isos"], 0)
        self.assertIn("NO DELTA", row["delta_coverage"])


if __name__ == "__main__":
    unittest.main()
