import unittest
from quantum_bridge import ReuploadingQuantumHybrid
from quantum_bridge.optimizers import fit_spsa


class AdaptiveSPSATests(unittest.TestCase):
    def setUp(self):
        self.x = [[-1,-1],[-1,1],[1,-1],[1,1]]
        self.y = [0,1,1,0]

    def test_circuit_count_scales_with_examples_not_parameters(self):
        model = ReuploadingQuantumHybrid(2, depth=3, seed=11)
        result = fit_spsa(model, self.x, self.y, epochs=4, min_shots=8, max_shots=32)
        self.assertEqual(result["total_circuits_run"], 2 * len(self.x) * 4)
        self.assertEqual(result["circuit_evaluations_per_step"], 2 * len(self.x))
        self.assertEqual(result["quantum_parameter_count"], 2*3*2+2)
        self.assertEqual(result["baseline_parameter_shift_circuits"], 4*len(self.x)*2*(2*3*2+2))
        self.assertGreater(result["circuit_evaluation_reduction_pct"], 0)

    def test_adaptive_shots_increase_and_restore_original_setting(self):
        model = ReuploadingQuantumHybrid(2, shots=None, seed=12)
        result = fit_spsa(model, self.x, self.y, epochs=5, min_shots=8, max_shots=64)
        self.assertEqual(model.shots, None)
        self.assertEqual(result["shots_by_epoch"][-1], 64)
        self.assertGreaterEqual(result["shots_by_epoch"][-1], result["shots_by_epoch"][0])
        self.assertEqual(result["total_shots_fired"], 2*len(self.x)*sum(result["shots_by_epoch"]))

    def test_rejects_invalid_shot_schedule(self):
        model = ReuploadingQuantumHybrid(2)
        with self.assertRaises(ValueError):
            fit_spsa(model, self.x, self.y, epochs=2, min_shots=64, max_shots=32)

    def test_model_parameters_remain_finite(self):
        model = ReuploadingQuantumHybrid(2, depth=2, seed=13)
        result = fit_spsa(model, self.x, self.y, epochs=3, min_shots=8, max_shots=16)
        values = model._params() + model.weights + [model.bias]
        self.assertTrue(all(abs(v) < float("inf") for v in values))
        self.assertEqual(len(result["history"]), 3)

    def test_hybrid_split_updates_head_without_extra_circuits(self):
        model = ReuploadingQuantumHybrid(2, depth=2, shots=64, seed=21)
        initial_weights = list(model.weights)
        initial_bias = model.bias
        result = fit_spsa(
            model, self.x, self.y, epochs=5, min_shots=16, max_shots=64,
            seed=7, head_learning_rate=0.2, head_momentum=0.5,
        )
        self.assertEqual(result["total_circuits_run"], 2 * len(self.x) * 5)
        self.assertEqual(result["classical_head_extra_circuits"], 0)
        self.assertEqual(
            result["classical_head_update"],
            "analytical_from_averaged_measured_features",
        )
        self.assertNotEqual(model.weights, initial_weights)
        self.assertNotEqual(model.bias, initial_bias)
        self.assertTrue(all(abs(v) < float("inf") for v in model._params() + model.weights + [model.bias]))

    def test_head_momentum_validation(self):
        model = ReuploadingQuantumHybrid(2, seed=22)
        with self.assertRaises(ValueError):
            fit_spsa(model, self.x, self.y, epochs=2, head_momentum=1.0)


if __name__ == "__main__":
    unittest.main()
