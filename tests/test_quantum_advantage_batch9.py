import unittest

import numpy as np

from experiments.quantum_advantage_batch9 import (
    build_hamiltonian, lattice_edges, paired_instance, run_benchmark,
)


class QuantumAdvantageBatch9Tests(unittest.TestCase):
    def test_periodic_lattice_edge_count(self):
        left, right, _ = lattice_edges(4)
        self.assertEqual(len(left), 3 * 4**3)
        self.assertEqual(len(right), 3 * 4**3)

    def test_hamiltonian_is_symmetric(self):
        left, right, field = lattice_edges(3)
        h = build_hamiltonian(left, right, np.ones_like(field), 3**3)
        self.assertEqual((h - h.T).nnz, 0)

    def test_paired_seed_is_reproducible(self):
        first = paired_instance(123, 3, 0.35, 0.15)[2]
        second = paired_instance(123, 3, 0.35, 0.15)[2]
        for name in first:
            np.testing.assert_array_equal(first[name], second[name])

    def test_shuffled_control_preserves_weight_multiset(self):
        _, _, arms = paired_instance(456, 3, 0.35, 0.15)
        np.testing.assert_allclose(
            np.sort(arms["gyroid_modulated"]),
            np.sort(arms["shuffled_weight_control"]),
        )

    def test_small_benchmark_passes_numerical_checks(self):
        report = run_benchmark([11, 12], n=2, times=9, bootstrap_resamples=100)
        self.assertEqual(report["status"], "PASS")
        self.assertEqual(len(report["runs"]), 2)
        self.assertTrue(all(check["pass"] for check in report["checks"]))
        self.assertIn("no QPU execution", report["claim_boundary"])


if __name__ == "__main__":
    unittest.main()
