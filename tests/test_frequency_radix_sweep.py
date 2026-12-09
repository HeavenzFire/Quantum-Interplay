"""Regression tests for frequency/radix sweep encoding and execution."""

import unittest

from experiments.frequency_radix_sweep import (
    FREQUENCIES, RADICES, radix_encode_unit, run_sweep,
)


class FrequencyRadixSweepTests(unittest.TestCase):
    def test_hyper_radix_is_valid_and_bounded(self):
        encoded = radix_encode_unit(1.0, 369963)
        self.assertEqual(encoded["radix"], 369963)
        self.assertEqual(encoded["decoded"], 1.0)
        self.assertEqual(encoded["absolute_error"], 0.0)
        self.assertGreaterEqual(encoded["digits"], 1)

    def test_all_radices_encode_same_value_within_fixed_budget(self):
        rows = [radix_encode_unit(0.375, radix) for radix in RADICES]
        self.assertTrue(all(0.0 <= row["decoded"] <= 1.0 for row in rows))
        self.assertTrue(all(row["absolute_error"] <= 2 ** (-min(20, row["effective_bits"] + 1))
                            for row in rows))

    def test_invalid_inputs_rejected(self):
        with self.assertRaises(ValueError):
            radix_encode_unit(1.1, 369963)
        with self.assertRaises(ValueError):
            radix_encode_unit(0.5, 1)

    def test_small_sweep_passes_and_is_complete(self):
        report = run_sweep([369963], n=2, times=9)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(len(report["runs"]), len(FREQUENCIES) * len(RADICES))
        self.assertTrue(all(check["pass"] for check in report["checks"]))


if __name__ == "__main__":
    unittest.main()
