"""Portable tests using only Python and the archived Stage 3 data."""
import copy
import json
from pathlib import Path
import unittest

from stage3 import GRID, signature
from panel_score import fit, evaluate, pick

ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / f"stage3-{name}.json").read_text())


def merge(mode):
    a, b = read(mode+"-1"), read(mode+"-2")
    a["results"] += b["results"]
    return a


class Replay(unittest.TestCase):
    def setUp(self):
        self.profile = read("profile")
        self.training = merge("train")
        self.test = merge("test")
        self.key = signature(self.training["cpu"])

    def test_archived_decisions(self):
        self.assertEqual(self.key, self.profile["key"])
        self.assertEqual(fit(self.training, GRID, self.key), self.profile)
        self.assertEqual(evaluate(self.test, GRID, self.profile), read("summary"))

    def test_identity_and_mixed_data(self):
        for field in ("model", "signature", "runtime"):
            other = dict(self.training["cpu"], **{field: "other"})
            self.assertNotEqual(signature(other), self.key)
        self.test["cpu"]["signature"] += 1
        with self.assertRaises(ValueError):
            evaluate(self.test, GRID, self.profile)

    def test_synthetic_winner(self):
        # Substitute a known fastest candidate for every width and size.
        # Verify that the result follows the measurements rather than a CPU list.
        for winner in (0, 2, 4):
            synthetic = copy.deepcopy(self.training)
            for row in synthetic["results"]:
                row["ticks"] = []
                for code in row["order"]:
                    methods = list(range(6))
                    cut = code % 6
                    methods = methods[cut:] + methods[:cut]
                    if code >= 6:
                        methods.reverse()
                    row["ticks"].extend(100 if m == winner else 125 for m in methods)
            chosen = fit(synthetic, GRID, self.key)["choices"]
            expected = {0:"fixed", 2:"unroll8", 4:"block64"}[winner]
            self.assertTrue(all(b == [expected]*3 for b in chosen.values()))

    def test_reject_bad_calibration(self):
        for field, value in [("n", 17), ("order", [1]*12), ("ticks", [0]*72),
                             ("phase", [0,1,2]), ("err", 1e-4), ("reps", 3)]:
            altered = copy.deepcopy(self.training)
            altered["results"][0][field] = value
            with self.assertRaises(ValueError):
                fit(altered, GRID, self.key)

    def test_fallback_and_ranges(self):
        for n in (12, 63, 1536, 8192):
            self.assertEqual(pick(self.profile, n, 32), "fixed")
        self.test["results"][0]["status"] = 1
        summary = evaluate(self.test, GRID, self.profile)
        self.assertEqual(summary["all"]["vsJit"]["count"],119)
        self.assertEqual(summary["all"]["vsFixed"]["count"],120)


if __name__ == "__main__":
    unittest.main()
