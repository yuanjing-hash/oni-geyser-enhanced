"""Regress the shipped 51-type balance against a clean pre-migration baseline.

The game resamples a saved roll before interpolating each range. The season
identity holds for every resulting interpolation weight; no game DLL is needed.
"""
import copy
import hashlib
import json
from pathlib import Path
import unittest


REPO = Path(__file__).resolve().parents[2]
SEASON_FIELDS = ("minYearLength", "maxYearLength", "minYearPercent", "maxYearPercent")


def lerp(low, high, weight):
    return low + (high - low) * weight


class GeyserBalanceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((REPO / "config/CustomizeGeyser.json").read_text(encoding="utf-8"))
        cls.fixture = json.loads((REPO / "docs/tests/fixtures/geyser-balance-baseline.json").read_text(encoding="utf-8"))
        cls.current = {row["id"]: row for row in cls.config["Geysers"]}
        cls.baseline = {row["id"]: row for row in cls.fixture["Geysers"]}

    def test_all_51_types_keep_single_rate_increase_and_correct_season_ranges(self):
        self.assertEqual(len(self.config["Geysers"]), 51)
        self.assertEqual(len(self.current), 51)
        self.assertEqual(self.current.keys(), self.baseline.keys())
        for geyser_id, row in self.current.items():
            with self.subTest(geyser_id=geyser_id):
                old = self.baseline[geyser_id]
                for field in ("minRatePerCycle", "maxRatePerCycle"):
                    self.assertAlmostEqual(row[field], old[field] * 1.2)
                for field in SEASON_FIELDS[:2]:
                    self.assertEqual(row[field], old[field])
                for field in SEASON_FIELDS[2:]:
                    self.assertAlmostEqual(row[field], 1 - 0.8 * (1 - old[field]))
                    self.assertGreater(row[field], old[field])
                    self.assertLess(row[field], 1)

    def test_endpoint_and_fixed_roll_season_durations(self):
        for geyser_id, row in self.current.items():
            old = self.baseline[geyser_id]
            for length_roll in (0, 0.5, 1):
                before_length = lerp(old["minYearLength"], old["maxYearLength"], length_roll)
                after_length = lerp(row["minYearLength"], row["maxYearLength"], length_roll)
                for fraction_roll in (0, 0.1, 0.25, 0.5, 0.75, 0.9, 1):
                    with self.subTest(geyser_id=geyser_id, length=length_roll, fraction=fraction_roll):
                        before_fraction = lerp(old["minYearPercent"], old["maxYearPercent"], fraction_roll)
                        after_fraction = lerp(row["minYearPercent"], row["maxYearPercent"], fraction_roll)
                        before_active = before_length * before_fraction
                        before_dormant = before_length * (1 - before_fraction)
                        after_active = after_length * after_fraction
                        after_dormant = after_length * (1 - after_fraction)
                        self.assertAlmostEqual(after_dormant, 0.8 * before_dormant, places=7)
                        self.assertAlmostEqual(after_active, before_active + 0.2 * before_dormant, places=7)
                        self.assertGreater(after_active, before_active)
                        self.assertAlmostEqual(after_active + after_dormant, before_length)
                        active_ratio = after_active / before_active
                        self.assertGreaterEqual(active_ratio + 1e-12, 1.05)
                        self.assertLessEqual(active_ratio, 1.30 + 1e-12)
                        # Unchanged iteration duty: full-season mean scales by
                        # the rate multiplier and new/old active fraction.
                        self.assertGreaterEqual(1.2 * active_ratio + 1e-12, 1.26)
                        self.assertLessEqual(1.2 * active_ratio, 1.56 + 1e-12)
        self.assertAlmostEqual(100 * (1 - 0.8 * (1 - 0.6)), 68)

    def test_all_nonseason_settings_are_preserved(self):
        # This protects IDs, names, animations, geometry, rate and iteration
        # fields, plus root settings, without distributing a personal backup.
        projection = copy.deepcopy(self.config)
        for row in projection["Geysers"]:
            for field in SEASON_FIELDS:
                del row[field]
        digest = hashlib.sha256(json.dumps(projection, ensure_ascii=False, sort_keys=True,
                                           separators=(",", ":")).encode()).hexdigest()
        self.assertEqual(digest, self.fixture["preserved_nonseason_config_sha256"])


if __name__ == "__main__":
    unittest.main()
