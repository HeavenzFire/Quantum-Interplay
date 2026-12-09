# Vortex-style modular math: definition and experiment gate

## Mathematical definition

`digital_root` implements the base-10 digital root. Repeated doubling modulo 9 from 1 gives the six-cycle `1, 2, 4, 8, 7, 5`; from 3 it gives `3, 6`.

For a real input x, period T, and harmonic k, the feature map appends `sin(2πkx/T)` and `cos(2πkx/T)`. There is an important redundancy to remove: modulo 9, harmonics 8, 7, and 5 are the conjugates of 1, 2, and 4. They reproduce the same cosine terms and sign-flipped sine terms. The default nonredundant frequencies are therefore `(1, 2, 4)`.

## Two feature-map modes

- `vortex_transform`: append six values per input scalar (three sine/cosine pairs). With original features retained, the output width is 7× the input width.
- `vortex_project`: compress the three harmonic pairs into two normalized coordinates per scalar. With original features retained, the output width is 3× the input width. This is more practical for small state-vector circuits.

```python
from quantum_bridge.vortex_math import vortex_transform, vortex_project
x_full = vortex_transform(x, period=9.0)
x_compact = vortex_project(x, period=9.0)
```

Period 9 is a modeling choice, not a universal constant. Scale inputs using training data only, then freeze that transform for validation/test to prevent leakage.

## Required benchmark controls

Compare on identical splits and seeds: raw features; standard Fourier features with the same number of terms; the nonredundant vortex harmonics; shuffled-harmonic control; and a parameter-matched non-vortex baseline. Report held-out accuracy, cross-entropy, calibration, parameter count, circuit evaluations, shots, runtime, and seed-wise confidence intervals. Include period/harmonic ablations.

These are modular arithmetic and Fourier feature maps—not a new physical law, quantum operation, or evidence of energy extraction. Any positive result is limited to the tested workloads; null results are valid.