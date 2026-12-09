"""Batch 10: geometric gyroid links and noncommuting SU(2) tensor braids.

Classical CPU simulation of a two-component single-particle tight-binding model.
This is not a quantum-hardware experiment and cannot establish quantum advantage.
"""
import csv
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np
from scipy.linalg import eigh
from scipy.stats import t as student_t

OUT = Path(__file__).resolve().parent
N = 4
SITES = N ** 3
DIM = 2 * SITES
ALPHA = 0.25
BETA = 0.35
DISORDER_LEVELS = [0.0, 0.10, 0.25]
REPLICATES = 8
TIMES = np.linspace(0.0, 6.0, 121)
MASTER_SEED = 20261209
SOURCE = 0
TARGET = 2 + N * (2 + N * 2)  # (2,2,2)


def idx(x, y, z):
    return (x % N) + N * ((y % N) + N * (z % N))


def gyroid(x, y, z):
    a, b, c = 2 * math.pi * x, 2 * math.pi * y, 2 * math.pi * z
    return (math.sin(a) * math.cos(b)
            + math.sin(b) * math.cos(c)
            + math.sin(c) * math.cos(a))


def unit_vector(v):
    v = np.asarray(v, dtype=float)
    norm = np.linalg.norm(v)
    return v / norm if norm else np.array([1.0, 0.0, 0.0])


# Pauli matrices. The link is evaluated analytically, avoiding matrix expm.
SIGMA = (
    np.array([[0, 1], [1, 0]], dtype=complex),
    np.array([[0, -1j], [1j, 0]], dtype=complex),
    np.array([[1, 0], [0, -1]], dtype=complex),
)
IDENTITY = np.eye(2, dtype=complex)


def su2_link(axis, angle):
    n = unit_vector(axis)
    generator = n[0] * SIGMA[0] + n[1] * SIGMA[1] + n[2] * SIGMA[2]
    return math.cos(angle) * IDENTITY + 1j * math.sin(angle) * generator


def make_edges(include_diagonals):
    directions = [(1, 0, 0), (0, 1, 0), (0, 0, 1)]
    if include_diagonals:
        directions += [(1, 1, 0), (1, 0, 1), (0, 1, 1), (1, 1, 1)]
    edges = []
    for z in range(N):
        for y in range(N):
            for x in range(N):
                i = idx(x, y, z)
                for dx, dy, dz in directions:
                    j = idx(x + dx, y + dy, z + dz)
                    midpoint = (((x + 0.5 * dx) % N) / N,
                                ((y + 0.5 * dy) % N) / N,
                                ((z + 0.5 * dz) % N) / N)
                    edges.append((i, j, (dx, dy, dz), gyroid(*midpoint)))
    return edges


def build_hamiltonian(edges, arm, disorder, perturb, phase_noise, braid_shuffle):
    h = np.zeros((DIM, DIM), dtype=complex)
    for edge_no, (i, j, direction, field) in enumerate(edges):
        d = np.asarray(direction, dtype=float)
        weight = 1.0
        if arm in ("gyroid_scalar", "gyroid_tensor", "gyroid_tensor_shuffled"):
            weight *= 1.0 + ALPHA * math.tanh(field)
        weight *= 1.0 + disorder * perturb[edge_no]
        if arm in ("geometry_only", "gyroid_scalar", "gyroid_tensor",
                   "gyroid_tensor_shuffled", "random_tensor"):
            # Geometric connectivity is selected by the caller's edge set.
            pass

        link = IDENTITY
        if arm in ("gyroid_tensor", "gyroid_tensor_shuffled", "random_tensor"):
            if arm == "gyroid_tensor":
                axis = np.cross(d, np.array([0.0, 0.0, 1.0]))
                if np.linalg.norm(axis) < 1e-9:
                    axis = np.cross(d, np.array([0.0, 1.0, 0.0]))
                angle = BETA * math.tanh(field) + phase_noise[edge_no]
            elif arm == "gyroid_tensor_shuffled":
                axis, angle = braid_shuffle[edge_no]
                angle += phase_noise[edge_no]
            else:
                axis, angle = braid_shuffle[edge_no]
                angle += phase_noise[edge_no]
            link = su2_link(axis, angle)

        block = -weight * link
        si, sj = slice(2 * i, 2 * i + 2), slice(2 * j, 2 * j + 2)
        h[si, sj] = block
        h[sj, si] = block.conj().T
    return h


def ci95(values):
    a = np.asarray(values, dtype=float)
    mean = float(np.mean(a))
    if len(a) < 2:
        return {"mean": mean, "ci95_low": None, "ci95_high": None, "n": len(a)}
    half = float(student_t.ppf(0.975, len(a) - 1) *
                 np.std(a, ddof=1) / math.sqrt(len(a)))
    return {"mean": mean, "ci95_low": mean - half,
            "ci95_high": mean + half, "n": len(a)}


def simulate(h):
    herm_err = float(np.max(np.abs(h - h.conj().T)))
    eigvals, eigvecs = eigh(h)
    initial = np.zeros(DIM, dtype=complex)
    initial[2 * SOURCE] = 1.0
    coeff = eigvecs.conj().T @ initial
    probs = []
    max_norm_error = 0.0
    for tm in TIMES:
        psi = eigvecs @ (np.exp(-1j * eigvals * tm) * coeff)
        norm_error = abs(float(np.vdot(psi, psi).real) - 1.0)
        max_norm_error = max(max_norm_error, norm_error)
        target_slice = psi[2 * TARGET:2 * TARGET + 2]
        probs.append(float(np.vdot(target_slice, target_slice).real))
    probs = np.asarray(probs)
    return {
        "peak_probability": float(np.max(probs)),
        "peak_time": float(TIMES[int(np.argmax(probs))]),
        "time_average_probability": float(np.trapz(probs, TIMES) /
                                          (TIMES[-1] - TIMES[0])),
        "spectral_bandwidth": float(eigvals[-1] - eigvals[0]),
        "hermiticity_error": herm_err,
        "max_norm_error": max_norm_error,
    }


def main():
    started = time.time()
    nearest = make_edges(False)
    extended = make_edges(True)
    arms = {
        "cubic_baseline": (nearest, "cubic"),
        "geometry_only": (extended, "geometry_only"),
        "gyroid_scalar": (nearest, "gyroid_scalar"),
        "gyroid_tensor": (nearest, "gyroid_tensor"),
        "gyroid_tensor_extended": (extended, "gyroid_tensor"),
        "gyroid_tensor_shuffled": (nearest, "gyroid_tensor_shuffled"),
        "random_tensor": (nearest, "random_tensor"),
    }
    rows, checks = [], []
    for disorder in DISORDER_LEVELS:
        for rep in range(REPLICATES):
            seed = MASTER_SEED + int(disorder * 10000) + rep * 1013
            rng = np.random.default_rng(seed)
            # Shared-edge prefix draws preserve paired disorder and phase noise.
            max_edges = len(extended)
            perturb = rng.uniform(-1.0, 1.0, max_edges)
            phase_noise = rng.normal(0.0, 0.04, max_edges)
            gyroid_links = []
            for _, _, direction, field in extended:
                axis = np.cross(np.asarray(direction, dtype=float),
                                np.array([0.0, 0.0, 1.0]))
                if np.linalg.norm(axis) < 1e-9:
                    axis = np.cross(np.asarray(direction, dtype=float),
                                    np.array([0.0, 1.0, 0.0]))
                gyroid_links.append((axis, BETA * math.tanh(field)))
            shuffled_links = list(gyroid_links)
            rng.shuffle(shuffled_links)
            random_links = [(rng.normal(size=3), rng.uniform(-BETA, BETA))
                            for _ in range(max_edges)]
            for arm, (edge_set, model) in arms.items():
                p = perturb[:len(edge_set)]
                pn = phase_noise[:len(edge_set)]
                link_draws = (shuffled_links if arm == "gyroid_tensor_shuffled"
                              else random_links)
                h = build_hamiltonian(edge_set, arm, disorder, p, pn,
                                      link_draws[:len(edge_set)])
                result = simulate(h)
                checks.extend([
                    result["hermiticity_error"] < 1e-12,
                    result["max_norm_error"] < 1e-10,
                ])
                rows.append({
                    "disorder": disorder, "replicate": rep, "seed": seed,
                    "arm": arm, **result,
                })

    metrics = ("peak_probability", "time_average_probability",
               "spectral_bandwidth")
    summary = {}
    for disorder in DISORDER_LEVELS:
        group = [r for r in rows if r["disorder"] == disorder]
        summary[str(disorder)] = {
            arm: {metric: ci95([r[metric] for r in group if r["arm"] == arm])
                  for metric in metrics}
            for arm in arms
        }
        summary[str(disorder)]["paired_differences_vs_cubic"] = {}
        for arm in arms:
            if arm == "cubic_baseline":
                continue
            diffs = []
            for rep in range(REPLICATES):
                a = next(r["time_average_probability"] for r in group
                         if r["replicate"] == rep and r["arm"] == arm)
                b = next(r["time_average_probability"] for r in group
                         if r["replicate"] == rep and r["arm"] == "cubic_baseline")
                diffs.append(a - b)
            summary[str(disorder)]["paired_differences_vs_cubic"][arm] = ci95(diffs)

    report = {
        "title": "Batch 10 - geometric gyroid SU(2) tensor-link benchmark",
        "status": "PASS" if all(checks) else "FAIL",
        "numerical_checks_passed": int(sum(checks)),
        "numerical_checks_total": len(checks),
        "grid": [N, N, N], "sites": SITES, "spinor_dimension": DIM,
        "nearest_neighbor_edges": len(nearest),
        "extended_geometry_edges": len(extended),
        "source_site": SOURCE, "target_site": TARGET,
        "disorder_levels": DISORDER_LEVELS, "replicates_per_level": REPLICATES,
        "time_window": [float(TIMES[0]), float(TIMES[-1])],
        "time_points": len(TIMES), "master_seed": MASTER_SEED,
        "link_definition": "U=cos(theta)I+i sin(theta)(n dot sigma), an SU(2) link.",
        "tensor_hamiltonian": "H_ij=-w_ij U_ij; H_ji=H_ij dagger.",
        "arms": list(arms),
        "paired_design": "Common random seed and shared-edge disorder/phase draws within each replicate.",
        "confidence_intervals": "Two-sided 95% Student-t intervals; paired time-average differences versus cubic baseline.",
        "summary": summary,
        "checks": {"hermiticity_and_norm": "all arm/replicate checks"},
        "limitations": [
            "Classical CPU eigensimulation of a two-component lattice model; no quantum hardware.",
            "Gyroid field is a periodic scalar modulation, not an atomistic gyroid surface.",
            "SU(2) links are a mathematical internal-degree-of-freedom model, not physical braiding.",
            "This benchmark does not establish quantum advantage, topological protection, or device performance.",
            "A finite grid, selected time window, and small replicate count make this exploratory.",
        ],
        "python": sys.version, "platform": platform.platform(),
        "numpy": np.__version__, "elapsed_seconds": round(time.time() - started, 3),
    }
    report_path = OUT / "phase-batch10-geometric-gyroid-braids-report.json"
    csv_path = OUT / "phase-batch10-geometric-gyroid-braids-replicates.csv"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    print(json.dumps({
        "status": report["status"],
        "checks_passed": report["numerical_checks_passed"],
        "checks_total": report["numerical_checks_total"],
        "nearest_edges": len(nearest), "extended_edges": len(extended),
        "summary": summary, "elapsed_seconds": report["elapsed_seconds"],
        "report": str(report_path), "replicates": str(csv_path),
    }, indent=2))
    raise SystemExit(0 if report["status"] == "PASS" else 1)


if __name__ == "__main__":
    main()
