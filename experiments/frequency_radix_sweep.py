"""Frequency and hyper-radix sensitivity sweep for the classical lattice toy model.

Radix is tested strictly as a finite-precision representation of the same
dimensionless evolution-rate multiplier. It does not change the underlying
mathematics or create a new physical frequency.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.sparse.linalg import expm_multiply

from experiments.quantum_advantage_batch9 import (
    build_hamiltonian, lattice_edges, node_index, paired_instance,
)

RADICES = (2, 3, 6, 9, 36, 369, 369963)
# Fibonacci ladder through 377, with 369 added as an explicit nearby control.
FIBONACCI_FREQUENCIES = (1, 2, 3, 5, 8, 13, 21, 34, 55, 89, 144, 233, 377)
SPECIAL_FREQUENCY = 369
FREQUENCIES = tuple(sorted(set(FIBONACCI_FREQUENCIES + (SPECIAL_FREQUENCY,))))
BIT_BUDGET = 64


def radix_encode_unit(value: float, radix: int, bit_budget: int = BIT_BUDGET) -> dict:
    """Quantize x in [0,1] with a radix place count under a fixed bit budget."""
    if not 2 <= radix <= 1_000_000:
        raise ValueError("radix must be between 2 and 1,000,000")
    if not math.isfinite(value) or not 0.0 <= value <= 1.0:
        raise ValueError("value must be finite and in [0, 1]")
    if bit_budget < 1:
        raise ValueError("bit_budget must be positive")
    digits = max(1, int(math.floor(bit_budget / math.log2(radix))))
    scale = radix ** digits
    integer = scale if value == 1.0 else min(scale, int(round(value * scale)))
    decoded = 1.0 if integer == scale else integer / scale
    return {
        "radix": radix, "digits": digits, "scale": str(scale),
        "effective_bits": math.log2(scale), "integer": str(integer),
        "decoded": decoded, "absolute_error": abs(decoded - value),
    }


def simulate_frequency(weights: np.ndarray, n: int, multiplier: float,
                       times: int = 257) -> dict:
    left, right, _ = lattice_edges(n)
    h = build_hamiltonian(left, right, weights, n ** 3)
    source = node_index(0, 0, 0, n)
    target = node_index(n // 2, n // 2, n // 2, n)
    initial = np.zeros(n ** 3, dtype=np.complex128)
    initial[source] = 1.0
    start = time.perf_counter()
    states = expm_multiply(
        (-1j * multiplier) * h, initial,
        start=0.0, stop=8.0, num=times, endpoint=True,
    )
    elapsed = time.perf_counter() - start
    norms = np.sum(np.abs(states) ** 2, axis=1)
    probs = np.abs(states[:, target]) ** 2
    return {
        "peak_target_probability": float(np.max(probs)),
        "peak_time": float(np.linspace(0.0, 8.0, times)[int(np.argmax(probs))]),
        "max_norm_error": float(np.max(np.abs(norms - 1.0))),
        "wall_time_seconds": elapsed,
    }


def run_sweep(seeds: list[int], n: int = 3, times: int = 257) -> dict:
    if not seeds or n < 2 or times < 3:
        raise ValueError("Require seeds, grid >= 2, and times >= 3")
    runs = []
    for seed in seeds:
        _, _, arms = paired_instance(seed, n, alpha=0.35, disorder=0.15)
        weights = arms["uniform_cubic"]
        for nominal_frequency in FREQUENCIES:
            normalized = nominal_frequency / max(FREQUENCIES)
            for radix in RADICES:
                encoding = radix_encode_unit(normalized, radix)
                decoded_frequency = encoding["decoded"] * max(FREQUENCIES)
                result = simulate_frequency(weights, n, decoded_frequency, times)
                runs.append({
                    "seed": seed, "nominal_frequency": nominal_frequency,
                    "decoded_frequency": decoded_frequency, **encoding,
                    **result,
                })

    checks = [
        {
            "seed": row["seed"], "frequency": row["nominal_frequency"],
            "radix": row["radix"], "check": "unitarity_norm",
            "pass": row["max_norm_error"] < 1e-8,
            "value": row["max_norm_error"],
        }
        for row in runs
    ]
    grouped = {}
    for frequency in FREQUENCIES:
        rows = [r for r in runs if r["nominal_frequency"] == frequency]
        grouped[str(frequency)] = {
            "mean_peak_probability": float(np.mean([r["peak_target_probability"] for r in rows])),
            "mean_runtime_seconds": float(np.mean([r["wall_time_seconds"] for r in rows])),
            "max_norm_error": float(max(r["max_norm_error"] for r in rows)),
            "max_radix_encoding_error": float(max(r["absolute_error"] for r in rows)),
        }
    return {
        "schema_version": "1.0",
        "experiment": "classical_lattice_frequency_and_radix_sensitivity",
        "status": "PASS" if all(c["pass"] for c in checks) else "FAIL",
        "claim_boundary": (
            "Classical sparse-matrix CPU simulation only. Radix changes finite-precision "
            "encoding of the same scalar; it is not a physical degree of freedom or quantum advantage."
        ),
        "configuration": {
            "seeds": seeds, "grid": [n, n, n], "frequencies": list(FREQUENCIES),
            "fibonacci_frequencies": list(FIBONACCI_FREQUENCIES),
            "special_frequency_369": SPECIAL_FREQUENCY,
            "radices": list(RADICES), "fixed_precision_bit_budget": BIT_BUDGET,
            "time_points": times, "time_window": [0.0, 8.0],
            "primary_metric": "peak target probability",
            "frequency_definition": "multiplier on the tight-binding Hamiltonian (hbar=1)",
            "radix_definition": "fixed-bit-budget quantization of normalized frequency in [0,1]",
        },
        "frequency_summary": grouped, "runs": runs, "checks": checks,
        "environment": {
            "python": sys.version, "platform": platform.platform(),
            "numpy": np.__version__, "scipy": scipy.__version__,
        },
        "accounting": {
            "reported": ["per-run wall-clock time"],
            "not_measured": ["energy", "hardware power", "QPU execution"],
        },
        "limitations": [
            "Changing the Hamiltonian multiplier changes the evolution rate and can move peaks relative to the fixed observation window.",
            "Peak probability is sampling-grid dependent; a finer time grid is required for convergence claims.",
            "Radix is a numeric encoding choice. At equal precision budgets, differences should be bounded by quantization error.",
            "Wall-clock timings are noisy and must not be interpreted as energy savings.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=5)
    parser.add_argument("--seed-start", type=int, default=369963)
    parser.add_argument("--grid", type=int, default=3)
    parser.add_argument("--times", type=int, default=257)
    parser.add_argument("--output", type=Path, default=Path("frequency-radix-report.json"))
    args = parser.parse_args()
    report = run_sweep(list(range(args.seed_start, args.seed_start + args.seeds)),
                       n=args.grid, times=args.times)
    encoded = json.dumps(report, indent=2, sort_keys=True).encode("utf-8")
    args.output.write_bytes(encoded)
    print(json.dumps({
        "status": report["status"], "runs": len(report["runs"]),
        "checks_passed": sum(c["pass"] for c in report["checks"]),
        "checks_total": len(report["checks"]),
        "sha256": hashlib.sha256(encoded).hexdigest(),
        "frequency_summary": report["frequency_summary"],
    }, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
