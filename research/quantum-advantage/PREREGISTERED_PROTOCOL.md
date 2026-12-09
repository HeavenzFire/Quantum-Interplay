# Quantum Advantage Program — Preregistered Research Protocol

**Status:** protocol only; no quantum advantage has been demonstrated.
**Repository context:** Quantum Interplay numerical lattice experiments and the compounding-advantage benchmark work.
**Rule:** never label an emulator result as quantum hardware evidence.

## Objective

Identify a narrowly defined computational task for which a quantum processor provides a reproducible, statistically defensible advantage over the strongest practical classical methods at matched problem quality and resource accounting.

A speedup claim requires all of:
1. A task with a useful, precisely specified output and success criterion.
2. A quantum-hardware execution path with calibration and device metadata.
3. Strong classical baselines, including optimized sparse, tensor-network, GPU, and problem-specific methods where applicable.
4. Matched accuracy / confidence targets and transparent tuning budgets.
5. End-to-end wall-clock, energy, memory, and monetary cost accounting.
6. Independent repetitions, uncertainty intervals, and preserved negative results.

## Track A — scientific application (preferred long-term value)

Use the existing lattice / geometry work as a model-development foundation, but do not use the current 4x4x4 single-particle tight-binding toy as a hardness claim. A single-particle sparse Hamiltonian can often be simulated efficiently classically.

Candidate progression:
- Validate the current Hamiltonian, boundary conditions, Hermiticity, and conservation laws.
- Define a genuinely interacting many-body extension (for example, interacting fermions or bosons) with explicit physical assumptions.
- Predeclare observables such as energy, correlation functions, or transport quantities and target error bars.
- Compare against exact diagonalization at small sizes, then best available tensor-network, quantum Monte Carlo (where sign-problem conditions permit), sparse Krylov, and GPU baselines.
- Increase system size and interaction complexity only when all methods are compared at equal output accuracy.

**Gate A:** proceed only if a QPU result matches the target observable within its declared uncertainty and beats the best classical baseline in end-to-end cost at the same accuracy.

## Track B — computational sampling (fastest falsifiable hardware test)

Use a standardized random-circuit sampling / heavy-output or cross-entropy benchmark only as a computational benchmark, not as an application-value claim.
- Freeze circuit families, depths, qubit counts, and instance seeds before execution.
- Use held-out instances for final scoring.
- Validate small instances against exact statevector probabilities.
- For larger instances, use multiple independent classical estimators and report where classical verification becomes approximate.
- Report device calibration, gate/readout error, compilation overhead, queue time, shots, postselection, and confidence intervals.
- Include spoofing-aware classical baselines; do not compare only against naive statevector simulation.

**Gate B:** no advantage claim unless the quantum output passes predeclared statistical tests and end-to-end resource accounting beats the strongest applicable classical strategy.

## Optimization research — preserve the current useful lead

The adaptive-SPSA experiment is an optimizer-efficiency hypothesis, not evidence of quantum speedup. Keep it as a separate factor:
- Compare SPSA, parameter-shift, and best classical optimizers under equal objective-evaluation, shot, wall-clock, and tuning budgets.
- Report objective quality versus total evaluations and wall-clock.
- Ablate adaptive shots, momentum, frequency features, and geometry features one at a time.
- Use multiple problem families and held-out seeds; XOR is a smoke test only.
- Count classical-head work and all preprocessing in the total budget.

## Required experimental record

Each run must persist:
- source commit, environment lockfile, device/backend and calibration snapshot;
- problem instance, seed, circuit/model specification, and compiler settings;
- objective quality and uncertainty;
- quantum shots / circuit executions / retries / discarded shots;
- classical CPU/GPU time, peak memory, and tuning budget;
- end-to-end wall-clock, energy (only when actually measured), and cost;
- all failures, null results, and excluded runs with reasons.

## Statistical and reporting rules

- Pre-register primary metric, stopping rule, sample size, and exclusion criteria.
- Use paired instances and seeds where possible.
- Report effect sizes and 95% confidence intervals, not only best runs or p-values.
- Correct for multiple comparisons when sweeping variants.
- Keep exploratory and confirmatory datasets separate.
- A result that wins only against an intentionally weak baseline is a failure.
- Distinguish algorithmic query/sample complexity, simulator runtime, QPU runtime, and total application runtime.

## Current evidence ledger

- Existing adaptive SPSA result: 55.75% fewer simulated shots than the fixed-shot comparison in the reported three-seed XOR experiment, with identical training accuracy. This is an emulator-side resource result only.
- Existing quantum-only SPSA / classical-head split: committed, but an accuracy improvement has not been confirmed.
- Existing lattice README describes a classical CPU simulation of a 4x4x4 single-particle tight-binding model; its checks are numerical validation, not quantum advantage.
- No physical QPU result, measured energy advantage, or end-to-end quantum speedup is currently established.

## Decision

Do not optimize for a headline. Optimize for a result that survives the strongest fair baseline. If neither track passes its gate, publish the null result and revise the hypothesis.
