import math
import unittest

from benchmarks.run_radix_massive import (
    BASES, make_large_dataset, radix_encode, fourier_encode,
    pooled_harmonics_encode, encode,
)


class RadixMassiveTests(unittest.TestCase):
    def test_large_dataset_is_deterministic_and_split_sizes_are_fixed(self):
        for workload in ("xor", "rings", "moons"):
            a = make_large_dataset(workload, 123)
            b = make_large_dataset(workload, 123)
            self.assertEqual(a, b)
            self.assertEqual([len(a[i]) for i in range(6)], [600, 600, 200, 200, 200, 200])

    def test_all_radix_bases_have_matched_eight_feature_width(self):
        xs = [[-1.0, 0.0], [0.25, 1.0]]
        for base in BASES:
            encoded = radix_encode(xs, base)
            self.assertEqual(len(encoded[0]), 8)
            self.assertTrue(all(math.isfinite(v) for row in encoded for v in row))

    def test_fourier_control_width_matches_radix(self):
        xs = [[-0.5, 0.5], [0.1, -0.9]]
        self.assertEqual(len(fourier_encode(xs)[0]), 8)
        self.assertEqual(len(encode(xs, "radix_8")[0]), 8)

    def test_projection_widths_match_and_are_finite(self):
        xs = [[-0.5, 0.5], [0.1, -0.9]]
        fourier = pooled_harmonics_encode(xs, (1, 2, 3))
        vortex = pooled_harmonics_encode(xs, (1, 2, 4))
        self.assertEqual(len(fourier[0]), 4)
        self.assertEqual(len(vortex[0]), 4)
        self.assertTrue(all(math.isfinite(v) for rows in (fourier, vortex) for row in rows for v in row))


if __name__ == "__main__":
    unittest.main()
