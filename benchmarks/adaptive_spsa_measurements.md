# Adaptive SPSA measurement: connected Windows emulator

Date: 2026-12-09
Device: ZDH
Workload: 4 XOR examples, 2 features, 20 epochs
Shot schedule: 64 to 1,024, adaptive
Execution: classical state-vector and finite-shot emulation; no QPU and no power meter

| Depth | Quantum parameters | SPSA circuit evaluations | Parameter-shift reference | Circuit evaluations reduced | Shots fired | Shot reduction vs fixed 1,024 |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 6 | 160 | 960 | 83.33% | 75,576 | 53.87% |
| 2 | 10 | 160 | 1,600 | 90.00% | 75,576 | 53.87% |
| 4 | 18 | 160 | 2,880 | 94.44% | 75,576 | 53.87% |
| 8 | 34 | 160 | 5,440 | 97.06% | 75,576 | 53.87% |

## Interpretation

- SPSA used exactly 2 x N circuit evaluations per epoch (N=4), independent of parameter count. Over 20 epochs this is 160 evaluations at every tested depth.
- The parameter-shift reference is 2 x P_quantum x N x epochs, where P_quantum = 2 x depth x features + features. Classical weights and bias are excluded because they do not require quantum parameter-shift circuit evaluations.
- Adaptive scheduling reduced shot count by 53.87% versus running the same SPSA circuit evaluations at 1,024 shots throughout.
- The 83.33%–97.06% figures are circuit-evaluation reductions relative to the parameter-shift reference at equal per-circuit shot schedules. They are not measured energy reductions.
- The recorded loss proxy was the mean of the plus/minus perturbed objective values, not a separate post-training validation loss. It must not be interpreted as convergence proof.
- This experiment is a small pipeline/accounting check. It does not demonstrate preserved accuracy, quantum advantage, QPU power reduction, or industry-scale performance.

## Reproduction

From the connected validation worktree:
`python benchmark_adaptive_spsa.py`

Automated tests: `python -m unittest discover -s tests -v` (10 passed).
