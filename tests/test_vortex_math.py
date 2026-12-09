import unittest
from quantum_bridge.vortex_math import (VORTEX_ORBIT, VORTEX_FREQUENCIES, digital_root,
    modular_orbit, vortex_embedding, vortex_projection, vortex_transform, vortex_project)

class VortexMathTests(unittest.TestCase):
    def test_doubling_orbit_and_nonredundant_frequencies(self):
        self.assertEqual(VORTEX_ORBIT, (1, 2, 4, 8, 7, 5))
        self.assertEqual(VORTEX_FREQUENCIES, (1, 2, 4))
        self.assertEqual(modular_orbit(), VORTEX_ORBIT)
        self.assertEqual(modular_orbit(3), (3, 6))
        self.assertEqual(modular_orbit(9), (0,))

    def test_digital_root(self):
        self.assertEqual([digital_root(n) for n in range(10)], list(range(10)))
        self.assertEqual(digital_root(18), 9)
        self.assertEqual(digital_root(999), 9)
        self.assertEqual(digital_root(-12345), 6)
        with self.assertRaises(TypeError): digital_root(True)

    def test_embedding_periodicity_and_unit_pairs(self):
        first, shifted = vortex_embedding(1.25), vortex_embedding(10.25)
        self.assertEqual(len(first), 6)
        for a, b in zip(first, shifted): self.assertAlmostEqual(a, b, places=12)
        for i in range(0, len(first), 2):
            self.assertAlmostEqual(first[i]**2 + first[i+1]**2, 1.0, places=12)

    def test_projection_and_transforms(self):
        projected = vortex_projection(1.25)
        self.assertEqual(len(projected), 2)
        transformed = vortex_transform([[0.0, 1.0], [2.0, 3.0]])
        self.assertEqual(len(transformed), 2)
        self.assertEqual(len(transformed[0]), 14)
        self.assertEqual(transformed[0][:2], [0.0, 1.0])
        compact = vortex_transform([[0.0, 1.0]], include_original=False, harmonics=(1,))
        self.assertEqual(len(compact[0]), 4)
        qubit_limited = vortex_project([[0.0, 1.0]])
        self.assertEqual(len(qubit_limited[0]), 6)

    def test_invalid_inputs(self):
        with self.assertRaises(ValueError): vortex_embedding(1.0, period=0)
        with self.assertRaises(ValueError): vortex_transform([[1.0], [1.0, 2.0]])
        with self.assertRaises(ValueError): vortex_transform([[float("nan")]])
        with self.assertRaises(ValueError): vortex_embedding(1.0, harmonics=())

if __name__ == "__main__": unittest.main()