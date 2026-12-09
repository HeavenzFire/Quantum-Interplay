# Reproducible benchmark campaign

Run from the repository root:

```bash
python -m benchmarks.compound_effects --seeds 5 --epochs 60 --shots 512
```

Outputs:
- `benchmark-results/raw_runs.csv`: one row per seed and configuration.
- `benchmark-results/summary.json`: means, standard deviations, and approximate 95% confidence intervals.

This campaign compares the current quantum-inspired hybrid *classical emulator* against a classical polynomial logistic baseline on a generated XOR classification workload. It also sweeps depth, optimizer, and exact/finite-shot execution. It is a development and methodology benchmark, not proof of quantum advantage or industry performance.

See `quantum_advantage_protocol.md` for claim criteria and the staged evidence gates.


## First measured run

See [initial_smoke_results.md](initial_smoke_results.md) for the first connected-machine smoke run, including negative findings and interaction estimates.
