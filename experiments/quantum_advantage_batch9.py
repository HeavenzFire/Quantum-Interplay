"""Paired disorder-robustness benchmark for the Quantum Interplay lattice toy model.

Classical sparse-matrix simulation only. This is not a quantum advantage benchmark.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import platform
import subprocess
import sys
import time
from pathlib import Path

import numpy as np
import scipy
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import expm_multiply


def node_index(x: int, y: int, z: int, n: int) -> int:
    return (x % n) + n * ((y % n) + n * (z % n))


def gyroid(x: float, y: float, z: float) -> float:
    a, b, c = 2 * np.pi * x, 2 * np.pi * y, 2 * np.pi * z
    return float(np.sin(a) * np.cos(b) + np.sin(b) * np.cos(c) + np.sin(c) * np.cos(a))


def lattice_edges(n: int) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    left, right, field = [], [], []
    for z in range(n):
        for y in range(n):
            for x in range(n):
                i = node_index(x, y, z, n)
                for dx, dy, dz in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
                    j = node_index(x + dx, y + dy, z + dz, n)
                    midpoint = ((x + 0.5 * dx) / n, (y + 0.5 * dy) / n, (z + 0.5 * dz) / n)
                    left.append(i)
                    right.append(j)
                    field.append(gyroid(*midpoint))
    return np.asarray(left), np.asarray(right), np.asarray(field)


def build_hamiltonian(left: np.ndarray, right: np.ndarray, weights: np.ndarray, nodes: int):
    rows = np.concatenate((left, right))
    cols = np.concatenate((right, left))
    values = np.concatenate((-weights, -weights)).astype(np.float64)
    return coo_matrix((values, (rows, cols)), shape=(nodes, nodes)).tocsr()


def paired_instance(seed: int, n: int, alpha: float, disorder: float):
    rng = np.random.default_rng(seed)
    left, right, field = lattice_edges(n)
    base = 1.0 + alpha * np.tanh(field)
    # One paired disorder realization is shared by all arms.
    noise = rng.uniform(-disorder, disorder, size=len(base))
    gyroid_weights = base * (1.0 + noise)
    shuffled = gyroid_weights.copy()
    rng.shuffle(shuffled)
    arms = {
        "uniform_cubic": np.ones_like(base) * (1.0 + noise),
        "gyroid_modulated": gyroid_weights,
        "shuffled_weight_control": shuffled,
    }
    return left, right, arms


def simulate_arm(left, right, weights, n: int, times: int) -> dict:
    nodes = n ** 3
    h = build_hamiltonian(left, right, weights, nodes)
    hermiticity_error = float(np.max(np.abs((h - h.T).data))) if (h - h.T).nnz else 0.0
    source, target = node_index(0, 0, 0, n), node_index(n // 2, n // 2, n // 2, n)
    initial = np.zeros(nodes, dtype=np.complex128)
    initial[source] = 1.0
    start = time.perf_counter()
    states = expm_multiply((-1j) * h, initial, start=0.0, stop=8.0, num=times, endpoint=True)
    elapsed = time.perf_counter() - start
    norms = np.sum(np.abs(states) ** 2, axis=1)
    probabilities = np.abs(states[:, target]) ** 2
    return {
        "peak_target_probability": float(np.max(probabilities)),
        "peak_time": float(np.linspace(0.0, 8.0, times)[int(np.argmax(probabilities))]),
        "max_norm_error": float(np.max(np.abs(norms - 1.0))),
        "hermiticity_max_abs_error": hermiticity_error,
        "wall_time_seconds": elapsed,
        "nodes": nodes,
        "undirected_edges": int(len(weights)),
    }


def bootstrap_mean_ci(values: np.ndarray, seed: int, resamples: int) -> dict:
    values = np.asarray(values, dtype=np.float64)
    rng = np.random.default_rng(seed)
    if len(values) == 0:
        raise ValueError("At least one paired observation is required")
    draws = rng.choice(values, size=(resamples, len(values)), replace=True).mean(axis=1)
    return {
        "mean": float(np.mean(values)),
        "ci95_low": float(np.quantile(draws, 0.025)),
        "ci95_high": float(np.quantile(draws, 0.975)),
        "n": int(len(values)),
    }


def git_revision() -> str | None:
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], stderr=subprocess.DEVNULL, text=True
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def run_benchmark(seeds: list[int], n: int = 4, alpha: float = 0.35,
                  disorder: float = 0.15, times: int = 81,
                  bootstrap_resamples: int = 2000) -> dict:
    if n < 2 or times < 3 or not seeds:
        raise ValueError("Require grid >= 2, time points >= 3, and at least one seed")
    per_seed = []
    for seed in seeds:
        left, right, arms = paired_instance(seed, n, alpha, disorder)
        outcomes = {name: simulate_arm(left, right, weights, n, times)
                    for name, weights in arms.items()}
        per_seed.append({"seed": int(seed), "arms": outcomes})

    comparisons = {}
    reference = "uniform_cubic"
    for candidate in ("gyroid_modulated", "shuffled_weight_control"):
        diffs = np.array([
            row["arms"][candidate]["peak_target_probability"]
            - row["arms"][reference]["peak_target_probability"]
            for row in per_seed
        ])
        comparisons[f"{candidate}_minus_{reference}"] = bootstrap_mean_ci(
            diffs, seed=20261209, resamples=bootstrap_resamples
        )

    checks = []
    for row in per_seed:
        for arm, result in row["arms"].items():
            checks.extend([
                {"seed": row["seed"], "arm": arm, "check": "hermitian",
                 "pass": result["hermiticity_max_abs_error"] < 1e-12,
                 "value": result["hermiticity_max_abs_error"]},
                {"seed": row["seed"], "arm": arm, "check": "norm_conservation",
                 "pass": result["max_norm_error"] < 1e-9,
                 "value": result["max_norm_error"]},
            ])

    return {
        "schema_version": "1.0",
        "experiment": "paired_disorder_robustness_classical_lattice",
        "status": "PASS" if all(item["pass"] for item in checks) else "FAIL",
        "claim_boundary": "Classical CPU simulation; no QPU execution and no quantum advantage claim.",
        "configuration": {
            "seeds": [int(s) for s in seeds], "grid": [n, n, n],
            "alpha": alpha, "disorder_uniform_fraction": disorder,
            "time_points": times, "time_window": [0.0, 8.0],
            "bootstrap_resamples": bootstrap_resamples,
            "primary_metric": "peak_probability_at_opposite_corner",
            "paired_design": "same per-seed disorder realization across all three arms",
        },
        "comparisons": comparisons,
        "runs": per_seed,
        "checks": checks,
        "environment": {
            "python": sys.version, "platform": platform.platform(),
            "numpy": np.__version__, "scipy": scipy.__version__,
            "git_revision": git_revision(),
        },
        "accounting": {
            "reported": ["per-arm wall-clock simulation time"],
            "not_measured": ["energy", "monetary cost", "QPU queue time", "hardware execution"],
        },
        "limitations": [
            "Single-particle non-interacting toy model.",
            "Sparse classical propagation; no physical quantum processor is used.",
            "A higher target probability is model-specific and is not computational quantum advantage.",
            "Bootstrap intervals are descriptive; confirmatory sample size and primary hypothesis must be preregistered.",
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seeds", type=int, default=12, help="Number of paired seeds (default: 12)")
    parser.add_argument("--seed-start", type=int, default=20261209)
    parser.add_argument("--grid", type=int, default=4)
    parser.add_argument("--disorder", type=float, default=0.15)
    parser.add_argument("--times", type=int, default=81)
    parser.add_argument("--bootstrap", type=int, default=2000)
    parser.add_argument("--output", type=Path, default=Path("quantum-advantage-batch9-report.json"))
    args = parser.parse_args()
    report = run_benchmark(
        list(range(args.seed_start, args.seed_start + args.seeds)),
        n=args.grid, disorder=args.disorder, times=args.times,
        bootstrap_resamples=args.bootstrap,
    )
    encoded = json.dumps(report, indent=2, sort_keys=True).encode("utf-8")
    args.output.write_bytes(encoded)
    digest = hashlib.sha256(encoded).hexdigest()
    print(json.dumps({
        "status": report["status"], "runs": len(report["runs"]),
        "checks_passed": sum(c["pass"] for c in report["checks"]),
        "checks_total": len(report["checks"]), "report": str(args.output),
        "report_sha256": digest, "comparisons": report["comparisons"],
    }, indent=2))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
