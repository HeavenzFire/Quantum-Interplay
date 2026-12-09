import math
import unittest

from quantum_bridge.frequency_geometry import frequency_encode, geometric_encode


class FrequencyGeometryTests(unittest.TestCase):
    def test_frequency_width_and_periodicity(self):
        encoded = frequency_encode([[0.25, -0.5]], period=2.0, harmonics=(1, 2))
        self.assertEqual(len(encoded[0]), 8)
        shifted = frequency_encode([[2.25, 1.5]], period=2.0, harmonics=(1, 2))
        for a, b in zip(encoded[0], shifted[0]):
            self.assertAlmostEqual(a, b, places=12)

    def test_frequency_rejects_bad_inputs(self):
        with self.assertRaises(ValueError):
            frequency_encode([[1.0]])
        with self.assertRaises(ValueError):
            frequency_encode([[0.0, 1.0]], harmonics=())

    def test_geometry_radius_and_direction(self):
        out = geometric_encode([[3.0, 4.0]], radial_harmonics=(1, 2))
        self.assertEqual(len(out[0]), 7)
        self.assertAlmostEqual(out[0][0], 5.0)
        self.assertAlmostEqual(out[0][-2], 0.6)
        self.assertAlmostEqual(out[0][-1], 0.8)

    def test_geometry_rejects_nonfinite_values(self):
        with self.assertRaises(ValueError):
            geometric_encode([[math.inf, 0.0]])


if __name__ == "__main__":
    unittest.main()
