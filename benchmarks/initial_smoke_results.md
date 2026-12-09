# Initial benchmark smoke run

Date: 2026-12-09
Machine: connected Windows device ZDH
Python: recorded in generated summary.json
Command:
`python -m benchmarks.compound_effects --seeds 3 --epochs 8 --classical-epochs 200 --train-size 32 --test-size 48 --shots 64`

## Results and limits

This was a pipeline smoke test, not a statistically powered or fair head-to-head study. It used three seeds, 32 training examples and 48 held-out examples per seed. Critically, the classical baseline trained for 200 epochs while the hybrid models trained for only 8 epochs; these training budgets were not matched. The table is useful for checking that metrics and outputs are produced, but it must not be used to conclude that one model is better or faster under equal tuning budgets. The confidence intervals are approximate normal intervals and are especially unreliable at n=3.

| Configuration | Mean held-out accuracy | Mean train time |
|---|---:|---:|
| Classical polynomial logistic baseline | 0.632 | 0.0165 s |
| Hybrid emulator, depth 1, SPSA, exact | 0.556 | 0.0269 s |
| Hybrid emulator, depth 1, parameter-shift, exact | 0.556 | 0.0993 s |
| Hybrid emulator, depth 1, SPSA, 64-shot emulation | 0.556 | 0.0688 s |
| Hybrid emulator, depth 1, parameter-shift, 64-shot emulation | 0.556 | 0.2568 s |

The full raw CSV and JSON summary were written on the connected machine to:
`C:\Users\rucke\HeavenzFire\UnifiedField\QuantumLab\quantum-bridge-validation\benchmark-results\`

## Factor interaction

Paired depth (1 versus 2) x optimizer (SPSA versus parameter-shift), exact-emulation results:

- Accuracy difference-in-differences: -0.00694 (3 paired seeds).
- Test log-loss difference-in-differences: -0.00209.
- Training-time difference-in-differences: +0.1028 seconds (higher means slower).

This does not show a favorable compounding interaction. The current experiment is deliberately small and only measures depth/optimizer interactions; it does not yet establish code-level micro-optimization multipliers.

## Interpretation

- This run provides no evidence of quantum advantage. Every hybrid result was produced by a classical emulator.
- The classical polynomial baseline had higher observed mean accuracy in this smoke run, but the training budgets were mismatched (200 versus 8 epochs), so this is not a valid comparative-performance conclusion.
- Finite-shot emulation increased runtime without improving mean accuracy in this test.
- Parameter-shift was materially slower than SPSA in this configuration.
- The next experiment must use larger held-out datasets, more seeds, hyperparameter tuning budgets matched across methods, and additional strong classical baselines before drawing conclusions about model quality.
