# Batch 9 benchmark results

- Workflow run: https://github.com/HeavenzFire/Quantum-Interplay/actions/runs/48353534899
- Tested commit: `8546a7f494c01084901b6f29c5bc2982dafa0f55`
- Artifact: `quantum-advantage-batch9-reports` (12-seed full report and smoke report)
- Full run: 12 paired seeds; 72/72 Hermiticity and norm-conservation checks passed.
- Unit tests: 5/5 passed.
- Execution: classical sparse-matrix CPU simulation only; no QPU execution.

## Full-run observations

| Arm | Mean peak target probability | Mean wall time (s) |
|---|---:|---:|
| Uniform cubic | 0.948823 | 0.018537 |
| Gyroid-modulated | 0.686500 | 0.017819 |
| Shuffled-weight control | 0.682389 | 0.018546 |

Paired mean differences in peak target probability relative to uniform cubic:

- Gyroid-modulated: -0.262323 (bootstrap 95% interval: -0.276692 to -0.248137; n=12).
- Shuffled control: -0.266434 (bootstrap 95% interval: -0.291486 to -0.241456; n=12).

## Interpretation and claim boundary

The gyroid-modulated arm was marginally faster in this small CPU simulation, but its peak target probability was substantially lower than the uniform baseline. The shuffled-weight control was similarly lower. This is evidence that the tested modulation changes dynamics, not evidence of an overall performance improvement, computational quantum advantage, or physical energy savings.

The bootstrap intervals are descriptive for this small experiment. Confirmatory work should preregister hypotheses and sample size, expand parameter sweeps, use independent replication, and compare against optimized classical baselines. Energy was not measured.
