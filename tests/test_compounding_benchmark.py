import unittest, math
from benchmarks.run_compounding_benchmark import make_dataset, encode, WORKLOADS

class CompoundingBenchmarkTests(unittest.TestCase):
    def test_split_sizes_and_determinism(self):
        for name in WORKLOADS:
            first = make_dataset(name, 17)
            second = make_dataset(name, 17)
            self.assertEqual(first, second)
            self.assertEqual([len(first[i]) for i in (0,1,2,3,4,5)], [120,120,40,40,40,40])

    def test_feature_widths_and_finiteness(self):
        xs = [[-0.5, 0.25], [0.2, -0.8]]
        raw, fourier, vortex = (encode(xs, method) for method in ("raw", "fourier", "vortex"))
        self.assertEqual(len(raw[0]), 2)
        self.assertEqual(len(fourier[0]), 8)
        self.assertEqual(len(vortex[0]), 4)
        for rows in (raw, fourier, vortex):
            self.assertTrue(all(math.isfinite(v) for row in rows for v in row))

if __name__ == "__main__": unittest.main()