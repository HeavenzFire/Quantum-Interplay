# Vortex feature benchmark: first five-seed results

## Verdict

**This experiment does not demonstrate a general vortex-feature advantage.** The vortex projection ties the raw-feature baseline on mean test accuracy for concentric rings, but loses to raw features on two-moons and only ties the width-matched Fourier control on XOR. It does not beat the width-matched Fourier control consistently.

## Protocol

- Device: Windows ZDH; Python 3.12.3.
- Execution: classical state-vector emulator with finite-shot training; exact state-vector inference for evaluation.
- Workloads: synthetic XOR, concentric rings, and two-moons.
- Seeds: 11, 22, 33, 44, 55.
- Each seed/workload used a deterministic 120/40/40 train/validation/test split.
- Training: hybrid SPSA, 40 epochs, depth 2, adaptive 64-to-256 shots.
- Features: raw two-dimensional inputs; width-matched conventional Fourier projection (three consecutive harmonics pooled to two coordinates per input); vortex projection (modular doubling-orbit harmonics 1, 2, 4 pooled to two coordinates per input).
- The transformed Fourier and vortex models both use four input features. This controls transformed feature width, not every possible source of inductive bias.
- Test data were not used for training or model selection.

## Mean held-out results

| Workload | Raw accuracy | Fourier accuracy | Vortex accuracy | Raw CE | Fourier CE | Vortex CE |
|---|---:|---:|---:|---:|---:|---:|
| XOR | 48.0% | 50.0% | 50.0% | 0.7033 | 0.7109 | 0.7085 |
| Rings | 72.5% | 70.5% | 72.5% | 0.6087 | 0.5898 | 0.6220 |
| Two-moons | 71.0% | 56.0% | 54.0% | 0.6165 | 0.6644 | 0.6824 |

Cross-entropy (CE) is lower when predictions are better calibrated and more confident in the correct class. Accuracy and CE do not tell exactly the same story: on rings, Fourier has the lowest mean CE while raw and vortex have higher accuracy.

## Paired vortex-minus-Fourier accuracy differences

| Workload | Mean paired difference |
|---|---:|
| XOR | 0.0 percentage points |
| Rings | +2.0 percentage points |
| Two-moons | -2.0 percentage points |

These are small exploratory results from five seeds and 40 test examples per seed/workload. They are not evidence of statistical significance or generalization to real-world data.

## Resource accounting

- Every method used 9,600 training circuit evaluations per run and 1,374,960 total shots per run under this optimizer schedule.
- Therefore vortex did **not** reduce circuit evaluations or shots relative to raw or Fourier in this experiment.
- The benchmark reports parameter-shift reference reductions of 90% for raw and 95% for four-feature transforms because the parameter-shift reference scales with the number of model parameters. This is a comparison to a theoretical parameter-shift accounting reference, not a measured speedup over the other feature maps.
- Mean training times (seconds): XOR raw 1.174, Fourier 2.238, vortex 2.372; rings raw 1.173, Fourier 2.220, vortex 2.174; moons raw 1.114, Fourier 2.197, vortex 2.128. Timings are hardware- and run-dependent; the transformed maps use twice as many model input features as raw.
- No physical energy was measured and no QPU hardware was used.

## Next experiment

Do not promote the vortex map as an advantage yet. The next useful step is a controlled ablation of period and harmonic sets, a stronger conventional Fourier baseline, more seeds and larger held-out sets, and hyperparameter tuning performed only on validation data. Include a classical non-quantum classifier to distinguish a feature-map effect from a benefit specific to the quantum-inspired model. Preserve per-seed paired outputs and confidence intervals.