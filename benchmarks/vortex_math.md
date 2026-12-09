# Vortex-style modular math: definition and experiment gate

## What is implemented

The optional `quantum_bridge.vortex_math` module formalizes three ordinary mathematical objects:

1. **Digital root:** for a nonzero integer, the base-10 digital root is its residue modulo 9, using 9 rather than 0 for nonzero multiples of 9. Zero maps to zero.
2. **Doubling orbit:** repeated multiplication by 2 modulo 9 starting at 1 gives `1, 2, 4, 8, 7, 5`. Starting at 3 gives `3, 6`; starting at 9 (residue 0) gives `0`.
3. **Periodic embedding:** for real input x, period T, and harmonic k, append `sin(2πkx/T)` and `cos(2πkx/T)`. The default harmonics are the six residues in the doubling orbit.

The embedding is a Fourier-style periodic encoding built from the modular cycle. It is not a new physical law, a quantum operation, or evidence of energy extraction.

## How to use

```python
from quantum_bridge.vortex_math import vortex_transform

# Append 12 periodic features per original scalar (six sine/cosine pairs).
x_encoded = vortex_transform(x, period=9.0, include_original=True)
```

Output width is 13 times the original input width with the default six harmonics. This can substantially increase circuit size; use a smaller harmonic subset or a classical preprocessing model when appropriate. Choose scaling and period using training data only, then freeze them for validation and test data to avoid leakage.

## Required benchmark

Compare on identical train/validation/test splits and seeds:
- original features only;
- standard Fourier features with the same number of sine/cosine terms;
- vortex-orbit harmonics;
- shuffled-harmonic control;
- a parameter-matched non-vortex baseline.

Report held-out accuracy, cross-entropy, calibration, parameter count, circuit evaluations, shot count, wall-clock time, and seed-wise confidence intervals. Include ablations for period and harmonic count. A gain over raw features alone is insufficient to attribute value to the vortex construction; it must also beat matched Fourier controls.

## Interpretation

A positive result supports this feature map only for the tested workloads and settings. It does not establish special causal, biological, energetic, or quantum properties. A null result is valid.