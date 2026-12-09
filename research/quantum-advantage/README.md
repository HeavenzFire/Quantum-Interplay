# Quantum Advantage Research Harness (v1)

This is the first executable experiment in the preregistered quantum-advantage program.

## Run

Python 3.12+; dependencies are the repository's NumPy and SciPy requirements.

```powershell
python -m pip install -r requirements.txt
python -m experiments.quantum_advantage_batch9 --seeds 12 --grid 4 --times 81
```

The command writes `quantum-advantage-batch9-report.json` in the current directory. For a quick smoke test:

```powershell
python -m experiments.quantum_advantage_batch9 --seeds 2 --grid 2 --times 9 --bootstrap 100 --output smoke-report.json
python -m unittest tests.test_quantum_advantage_batch9 -v
```

## Experimental design

For each seed, one disorder realization is generated and shared across three paired arms:
- uniform cubic hopping;
- gyroid-modulated hopping;
- shuffled gyroid-derived weights, preserving the same weight multiset.

The harness propagates a single-particle state using SciPy sparse `expm_multiply`, measures peak probability at the opposite corner, and reports paired mean differences with percentile-bootstrap 95% intervals. It records per-arm wall time and numerical Hermiticity / norm checks.

## Interpretation boundary

This is a classical sparse CPU experiment on a non-interacting toy lattice. It is useful for reproducibility and model validation, but it cannot demonstrate quantum advantage. No QPU adapter is wired in this version; no energy or monetary cost is claimed. A later hardware adapter must report backend identity, calibration, compilation, shots, queue time, failures, and uncertainty, and must be compared with strong classical baselines at matched output accuracy.

## Tests

`python -m unittest tests.test_quantum_advantage_batch9 -v`
