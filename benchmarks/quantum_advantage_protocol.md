# Quantum advantage and compounding optimization: evidence protocol

## Claim boundaries
The current `quantum_bridge` implementation uses a classical state-vector emulator. Its finite-shot mode samples classically generated measurement distributions. Neither mode is a quantum processor, and neither can establish quantum advantage. The current XOR result is a model-development check only.

## Track A — compounding optimization effects
1. Freeze workload, train/test split, seeds, hardware, software versions, and measurement rules before running.
2. Change one factor at a time, then run the full factorial combinations to estimate interactions.
3. Report accuracy, loss, wall-clock training and inference time, memory, energy where instrumented, and total end-to-end time.
4. Use paired seeds and publish raw per-seed records, not only averages.
5. Report mean, standard deviation, confidence intervals, and failures.
6. Distinguish additive effects from interactions. For two binary changes A and B, report the interaction as:
   `I_AB = Y_11 - Y_10 - Y_01 + Y_00`.
   A positive interaction on a higher-is-better metric is evidence of synergy in that metric; it is not automatically a multiplicative speedup.
7. For speedup factors, report the measured end-to-end ratio against the same frozen baseline. Do not multiply isolated speedups unless the components are independent and the combined workflow has been measured.

The initial script compares the existing emulator at depth 1/2, exact/finite-shot modes, and SPSA/parameter-shift, against a transparent classical polynomial-logistic XOR baseline. This is a methodology smoke test, not an industry-relevant quantum advantage benchmark.

## Track B — genuine quantum advantage
A claim requires:
- A specified practically relevant problem and input-size family, selected before seeing results.
- A physical quantum processor (or a justified quantum resource) with device, calibration, circuit, shot, queue, retry, and failure records.
- Strongest available classical algorithms, tuned fairly on documented hardware; include specialized methods, not only naive brute force.
- Identical solution-quality / error tolerance and success-probability requirements.
- Whole-workflow time-to-solution and cost: data preparation, compilation, queueing, execution, mitigation, post-processing, verification, and retries.
- Scaling curves across sizes, uncertainty, multiple instances, independent repetitions, and held-out instances.
- Open raw data, code, exact configurations, and reproducible instructions.
- Independent replication before broad claims.

A simulator can validate circuit logic, noise models, and algorithms; it cannot stand in for physical quantum execution in an advantage claim.

## Go/no-go gates
- Gate 1: deterministic correctness and unit tests.
- Gate 2: emulator versus strong classical baselines on held-out data.
- Gate 3: hardware feasibility and noise-aware quality.
- Gate 4: end-to-end scaling crossover with matched solution quality.
- Gate 5: independent reproduction.

No gate is passed by marketing language, a single seed, a single toy instance, or an isolated circuit-time measurement.
