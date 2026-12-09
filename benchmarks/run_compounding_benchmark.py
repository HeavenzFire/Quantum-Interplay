"""Reproducible feature-map benchmark on three synthetic workloads.

Runs classical state-vector / finite-shot emulation only. The fixed split is
120/40/40 per seed; the held-out test set is not used for model selection.
Feature-map widths differ by design and are recorded in every result.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import time
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from quantum_bridge.hybrid import ReuploadingQuantumHybrid
from quantum_bridge.optimizers import fit_spsa
from quantum_bridge.vortex_math import vortex_project
from quantum_bridge.frequency_geometry import frequency_encode, geometric_encode

WORKLOADS = ("xor", "rings", "moons")
METHODS = ("raw", "fourier", "frequency", "geometry", "vortex")


def make_dataset(name: str, seed: int, n: int = 200):
    rng = random.Random(seed)
    xs, ys = [], []
    if name == "xor":
        for _ in range(n):
            x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
            xs.append([x, y]); ys.append(int(x * y < 0))
    elif name == "rings":
        for i in range(n):
            label = i % 2
            angle = rng.random() * 2 * math.pi
            radius = (0.35 if label == 0 else 0.78) + rng.gauss(0, 0.055)
            xs.append([radius * math.cos(angle), radius * math.sin(angle)])
            ys.append(label)
    elif name == "moons":
        for i in range(n):
            label = i % 2
            angle = rng.random() * math.pi
            if label == 0:
                x, y = math.cos(angle), math.sin(angle)
            else:
                x, y = 1 - math.cos(angle), 0.5 - math.sin(angle)
            xs.append([x / 1.5 - 0.33, y / 1.5 - 0.33])
            ys.append(label)
    else:
        raise ValueError("unknown workload: " + name)
    order = list(range(n)); rng.shuffle(order)
    xs = [xs[i] for i in order]; ys = [ys[i] for i in order]
    return (xs[:120], ys[:120], xs[120:160], ys[120:160],
            xs[160:200], ys[160:200])


def encode(xs, method):
    if method == "raw":
        return [list(x) for x in xs]
    if method == "vortex":
        return vortex_project(xs, period=2.0, include_original=False)
    if method == "frequency":
        return frequency_encode(xs, period=2.0, harmonics=(1, 2))
    if method == "geometry":
        # Three radial harmonics plus angular sine/cosine: eight features.
        return geometric_encode(xs, radial_period=2.0,
                                radial_harmonics=(1, 2, 3), include_radius=False)
    if method == "fourier":
        rows = []
        for row in xs:
            encoded = []
            for value in row:
                phase = math.pi * (value % 2.0)
                sine = sum(math.sin(k * phase) for k in (1, 2, 3)) / math.sqrt(3)
                cosine = sum(math.cos(k * phase) for k in (1, 2, 3)) / math.sqrt(3)
                encoded.extend((sine, cosine))
            rows.append(encoded)
        return rows
    raise ValueError("unknown method: " + method)


def evaluate(model, xs, ys):
    probabilities = [model.predict_proba(x) for x in xs]
    loss = 0.0
    correct = 0
    for p, y in zip(probabilities, ys):
        p = min(max(p, 1e-12), 1 - 1e-12)
        loss -= y * math.log(p) + (1-y) * math.log(1-p)
        correct += int((p >= 0.5) == bool(y))
    return {"accuracy": correct / len(ys), "cross_entropy": loss / len(ys)}


def run_one(workload, seed, method, args):
    train_x, train_y, val_x, val_y, test_x, test_y = make_dataset(workload, seed)
    x_train, x_val, x_test = (encode(part, method) for part in (train_x, val_x, test_x))
    model = ReuploadingQuantumHybrid(len(x_train[0]), depth=args.depth,
                                     shots=args.max_shots, seed=seed)
    started = time.perf_counter()
    metrics = fit_spsa(model, x_train, train_y, epochs=args.epochs,
        min_shots=args.min_shots, max_shots=args.max_shots, seed=seed,
        head_learning_rate=args.head_learning_rate, head_momentum=0.5)
    train_seconds = time.perf_counter() - started
    model.shots = None
    return {
        "workload": workload, "seed": seed, "method": method,
        "feature_count": len(x_train[0]), "train_size": len(train_y),
        "validation_size": len(val_y), "test_size": len(test_y),
        "epochs": args.epochs, "train_seconds": train_seconds,
        "total_circuits": metrics["total_circuits_run"],
        "total_shots": metrics["total_shots_fired"],
        "circuit_reduction_vs_parameter_shift_pct": metrics["circuit_evaluation_reduction_pct"],
        "shot_reduction_vs_fixed_max_pct": metrics["adaptive_shot_reduction_vs_fixed_max_pct"],
        "validation": evaluate(model, x_val, val_y),
        "test": evaluate(model, x_test, test_y),
        "execution_kind": "classical_emulation", "hardware_execution": False,
        "energy_measured": False,
    }


def run(args):
    tasks = [(w, s, m) for w in WORKLOADS for s in args.seeds for m in METHODS]
    if args.workers == 1:
        results = [run_one(w, s, m, args) for w, s, m in tasks]
    else:
        from concurrent.futures import ProcessPoolExecutor
        with ProcessPoolExecutor(max_workers=args.workers) as pool:
            futures = [pool.submit(run_one, w, s, m, args) for w, s, m in tasks]
            results = [future.result() for future in futures]
    for row in results:
        print(json.dumps(row, sort_keys=True), flush=True)
    summary = {}
    for workload in WORKLOADS:
        summary[workload] = {}
        for method in METHODS:
            rows = [r for r in results if r["workload"] == workload and r["method"] == method]
            summary[workload][method] = {
                "mean_test_accuracy": statistics.mean(r["test"]["accuracy"] for r in rows),
                "mean_test_cross_entropy": statistics.mean(r["test"]["cross_entropy"] for r in rows),
                "mean_train_seconds": statistics.mean(r["train_seconds"] for r in rows),
                "mean_feature_count": statistics.mean(r["feature_count"] for r in rows),
            }
    payload = {"config": vars(args), "summary": summary, "runs": results,
        "note": "Exploratory emulator results; compare paired seed-wise results. No QPU or physical energy measurement."}
    output = Path(args.output); output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    print("SUMMARY " + json.dumps(summary, sort_keys=True), flush=True)
    print("WROTE " + str(output.resolve()), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--seeds", type=int, nargs="+", default=[11, 22, 33, 44, 55])
    parser.add_argument("--epochs", type=int, default=40)
    parser.add_argument("--depth", type=int, default=2)
    parser.add_argument("--min-shots", type=int, default=64)
    parser.add_argument("--max-shots", type=int, default=256)
    parser.add_argument("--head-learning-rate", type=float, default=0.1)
    parser.add_argument("--workers", type=int, default=1,
                        help="parallel independent workload/seed/method jobs")
    parser.add_argument("--output", default="artifacts/frequency_geometry_benchmark.json")
    run(parser.parse_args())
