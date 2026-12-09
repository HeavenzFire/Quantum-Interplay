"""Aggregate validation-selected candidates; keep test metrics descriptive only."""
import json, random, statistics
from pathlib import Path

root = Path("all-results")
docs = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("radix_*.json"))]
rows = [r for d in docs for r in d["runs"]]
methods = sorted({r["method"] for r in rows})
workloads = sorted({r["workload"] for r in rows})


def mean_ci(values, *, seed=20261209, draws=5000):
    """Percentile bootstrap CI for the mean across independent paired seeds."""
    if not values:
        return None, None, None
    mean = statistics.mean(values)
    if len(values) == 1:
        return mean, mean, mean
    rng = random.Random(seed)
    n = len(values)
    samples = []
    for _ in range(draws):
        samples.append(statistics.mean(values[rng.randrange(n)] for _ in range(n)))
    samples.sort()
    return mean, samples[int(0.025 * draws)], samples[min(draws - 1, int(0.975 * draws))]


summary = {}
for workload in workloads:
    summary[workload] = {}
    for method in methods:
        group = [r for r in rows if r["workload"] == workload and r["method"] == method]
        if not group:
            continue
        summary[workload][method] = {
            "n": len(group),
            "mean_validation_accuracy": statistics.mean(r["validation"]["accuracy"] for r in group),
            "mean_validation_cross_entropy": statistics.mean(r["validation"]["cross_entropy"] for r in group),
            "mean_validation_brier": statistics.mean(r["validation"]["brier"] for r in group),
            # Test values are reported descriptively only; no test-based ranking or paired wins.
            "descriptive_mean_test_accuracy": statistics.mean(r["test"]["accuracy"] for r in group),
            "descriptive_mean_test_cross_entropy": statistics.mean(r["test"]["cross_entropy"] for r in group),
            "descriptive_mean_test_brier": statistics.mean(r["test"]["brier"] for r in group),
            "mean_train_seconds": statistics.mean(r["train_seconds"] for r in group),
            "total_circuits": sum(r["total_circuits"] for r in group),
            "total_shots": sum(r["total_shots"] for r in group),
        }

    for method in methods:
        control_method = "fourier_projection" if method == "vortex_projection" else "fourier_k12"
        if method == control_method or method not in summary[workload]:
            continue
        control = {
            r["seed"]: r for r in rows
            if r["workload"] == workload and r["method"] == control_method
        }
        paired = [
            (r, control[r["seed"]]) for r in rows
            if r["workload"] == workload and r["method"] == method and r["seed"] in control
        ]
        if not paired:
            continue
        # Validation is the only metric used for screening and candidate selection.
        deltas = [a["validation"]["accuracy"] - b["validation"]["accuracy"] for a, b in paired]
        mean, low, high = mean_ci(deltas, seed=20261209 + sum(map(ord, workload + method)))
        item = summary[workload][method]
        item["paired_validation_accuracy_delta_vs_" + control_method] = mean
        item["paired_validation_accuracy_delta_bootstrap_95ci_vs_" + control_method] = [low, high]
        item["paired_validation_seed_wins_vs_" + control_method] = sum(d > 0 for d in deltas)
        item["paired_validation_seed_ties_vs_" + control_method] = sum(d == 0 for d in deltas)
        item["paired_validation_seed_losses_vs_" + control_method] = sum(d < 0 for d in deltas)

payload = {
    "run_count": len(rows),
    "method_count": len(methods),
    "workloads": workloads,
    "selection_policy": "Select finalists using validation metrics and paired validation deltas only. Test metrics are descriptive in this screening round and must not be used to tune or select.",
    "confirmation_policy": "After validation-based selection, run finalists with pre-registered settings and untouched confirmation seeds/test data.",
    "summary": summary,
    "runs": rows,
    "interpretation": "This is classical finite-shot emulation, not physical quantum hardware. A candidate is not declared superior from one workload or metric.",
}
Path("radix-massive-summary.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in summary.items()}, indent=2))
