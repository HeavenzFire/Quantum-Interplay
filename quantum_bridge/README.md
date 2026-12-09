# Quantum Bridge: data-reuploading hybrid engine

Dependency-free variational quantum/classical classifier with a classical state-vector emulator, finite-shot sampling, SPSA, and parameter-shift optimization.

## Scope
- shots=None: exact expectation values from a classical state vector.
- shots=N: sample N computational-basis outcomes per circuit evaluation.
- Both are classical emulation; hardware_execution is always false.
- No QPU, IBM/IonQ/Rigetti, Qiskit, or OpenQASM dispatch is implemented.
- Data re-uploading increases trainable Fourier-feature capacity; it does not guarantee useful universal approximation for every finite architecture or dataset.
- SPSA uses two objective evaluations per update (each objective evaluates the full dataset); parameter-shift cost scales with circuit parameter count.
- Finite-shot gradients are noisy; compare multiple seeds and report uncertainty.

## Run tests
From the repository root: python -m unittest discover -s tests -v

## Example
from quantum_bridge import ReuploadingQuantumHybrid
model = ReuploadingQuantumHybrid(2, depth=3, shots=1000, seed=7)
model.fit([[-1,-1],[-1,1],[1,-1],[1,1]],[0,1,1,0],epochs=50,optimizer="spsa")


## Adaptive SPSA

Use `from quantum_bridge import fit_spsa` to train with simultaneous perturbations and an adaptive finite-shot schedule. Circuit evaluations are `2 * number_of_samples` per epoch, not two total for the whole dataset. If the model starts with `shots=None`, training defaults to a 64-to-1,024 shot schedule and restores `shots=None` afterward. The optimizer returns exact circuit and shot accounting. These counters are not physical energy measurements; this package currently executes via classical emulation only.

See `benchmarks/adaptive_spsa_measurements.md` for the connected-machine measurement and limitations.
