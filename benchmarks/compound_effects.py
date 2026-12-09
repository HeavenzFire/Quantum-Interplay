"""Controlled QML-versus-classical benchmark and factorial interaction study.

This script benchmarks the existing CLASSICAL state-vector emulator. It cannot
establish quantum advantage. Results are intended to validate methodology and
identify model/optimizer effects before connecting real QPU hardware.
"""
import argparse
import csv
import json
import math
import platform
import random
import statistics
import time
from pathlib import Path

from quantum_bridge import ReuploadingQuantumHybrid


def make_data(seed, n):
    rng = random.Random(seed)
    data = []
    for _ in range(n):
        x1, x2 = rng.uniform(-1, 1), rng.uniform(-1, 1)
        data.append(([x1, x2], int(x1 * x2 < 0)))
    return data


def sigmoid(z):
    if z >= 0:
        e = math.exp(-min(z, 700))
        return 1 / (1 + e)
    e = math.exp(max(z, -700))
    return e / (1 + e)


class ClassicalPolynomialLogistic:
    """Strong transparent classical baseline with an explicit x1*x2 feature."""
    def __init__(self, lr=0.15, epochs=500):
        self.lr, self.epochs = lr, epochs
        self.w = [0.0] * 3
        self.b = 0.0

    @staticmethod
    def phi(x):
        return [x[0], x[1], x[0] * x[1]]

    def fit(self, rows):
        for _ in range(self.epochs):
            gw = [0.0] * 3
            gb = 0.0
            for x, y in rows:
                f = self.phi(x)
                d = sigmoid(self.b + sum(a*b for a,b in zip(self.w, f))) - y
                gb += d
                for j in range(3):
                    gw[j] += d * f[j]
            n = len(rows)
            self.w = [a - self.lr*g/n for a,g in zip(self.w,gw)]
            self.b -= self.lr * gb/n

    def predict_proba(self, x):
        return sigmoid(self.b + sum(a*b for a,b in zip(self.w,self.phi(x))))


def metrics(model, rows):
    correct, losses = 0, []
    start = time.perf_counter()
    for x, y in rows:
        p = min(max(model.predict_proba(x), 1e-12), 1-1e-12)
        correct += int((p >= .5) == bool(y))
        losses.append(-(y*math.log(p)+(1-y)*math.log(1-p)))
    elapsed = time.perf_counter() - start
    return correct/len(rows), sum(losses)/len(losses), elapsed


def run(args):
    results = []
    for seed in range(args.seed_start, args.seed_start + args.seeds):
        train = make_data(seed, args.train_size)
        test = make_data(seed + 100000, args.test_size)
        X, Y = [x for x,y in train], [y for x,y in train]

        classical = ClassicalPolynomialLogistic(epochs=args.classical_epochs)
        t0 = time.perf_counter()
        classical.fit(train)
        classical_train_s = time.perf_counter() - t0
        ca, cl, cp = metrics(classical, test)
        results.append({
            "seed":seed,"model":"classical_polynomial_logistic","depth":0,
            "optimizer":"gradient_descent","shots":"n/a","accuracy":ca,
            "test_log_loss":cl,"train_seconds":classical_train_s,
            "predict_seconds":cp,"execution_kind":"classical_cpu"
        })

        for depth in (1, 2):
            for optimizer in ("spsa", "parameter-shift"):
                for shots in (None, args.shots):
                    model = ReuploadingQuantumHybrid(2, depth=depth, shots=shots, seed=seed)
                    t0 = time.perf_counter()
                    model.fit(X, Y, epochs=args.epochs, learning_rate=args.learning_rate,
                              optimizer=optimizer)
                    train_s = time.perf_counter() - t0
                    acc, loss, pred_s = metrics(model, test)
                    results.append({
                        "seed":seed,"model":"reuploading_hybrid_emulator","depth":depth,
                        "optimizer":optimizer,"shots":"exact" if shots is None else shots,
                        "accuracy":acc,"test_log_loss":loss,"train_seconds":train_s,
                        "predict_seconds":pred_s,
                        "execution_kind":"exact_statevector_emulation" if shots is None else "finite_shot_emulation"
                    })
    return results


def summarize(rows):
    groups = {}
    for row in rows:
        key = (row["model"], row["depth"], row["optimizer"], str(row["shots"]), row["execution_kind"])
        groups.setdefault(key, []).append(row)
    summary = []
    for key, values in groups.items():
        item = dict(zip(("model","depth","optimizer","shots","execution_kind"),key))
        for metric in ("accuracy","test_log_loss","train_seconds","predict_seconds"):
            vals = [v[metric] for v in values]
            mean = statistics.mean(vals)
            sd = statistics.stdev(vals) if len(vals)>1 else 0.0
            half = 1.96*sd/math.sqrt(len(vals)) if len(vals)>1 else None
            item[metric+"_mean"] = mean
            item[metric+"_sd"] = sd
            item[metric+"_ci95_halfwidth"] = half
        item["n_seeds"] = len(values)
        summary.append(item)
    # Paired 2x2 factorial interaction for depth x optimizer, exact mode only.
    cells = {}
    for row in rows:
        if row["model"] == "reuploading_hybrid_emulator" and row["shots"] == "exact":
            cells.setdefault((row["depth"], row["optimizer"]), {})[row["seed"]] = row
    interactions = []
    required = [(1,"spsa"),(1,"parameter-shift"),(2,"spsa"),(2,"parameter-shift")]
    if all(key in cells for key in required):
        common = set.intersection(*(set(cells[key]) for key in required))
        for metric in ("accuracy","test_log_loss","train_seconds"):
            paired = []
            for seed in sorted(common):
                y11 = cells[(2,"parameter-shift")][seed][metric]
                y10 = cells[(2,"spsa")][seed][metric]
                y01 = cells[(1,"parameter-shift")][seed][metric]
                y00 = cells[(1,"spsa")][seed][metric]
                paired.append(y11-y10-y01+y00)
            interactions.append({
                "factors":"depth_2_vs_1 x parameter_shift_vs_spsa",
                "metric":metric,
                "paired_difference_in_differences_mean":statistics.mean(paired) if paired else None,
                "paired_values":paired,
                "n_paired_seeds":len(paired),
                "interpretation":"interaction estimate; positive is favorable only for higher-is-better metrics"
            })
    return summary, interactions


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seeds", type=int, default=5)
    p.add_argument("--seed-start", type=int, default=100)
    p.add_argument("--train-size", type=int, default=96)
    p.add_argument("--test-size", type=int, default=128)
    p.add_argument("--epochs", type=int, default=60)
    p.add_argument("--classical-epochs", type=int, default=500)
    p.add_argument("--learning-rate", type=float, default=.25)
    p.add_argument("--shots", type=int, default=512)
    p.add_argument("--out", default="benchmark-results")
    args = p.parse_args()
    if min(args.seeds,args.train_size,args.test_size,args.epochs,args.classical_epochs,args.shots) < 1:
        p.error("counts, epochs, and shots must be positive")

    rows = run(args)
    summary, interactions = summarize(rows)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    fields = sorted({k for row in rows for k in row})
    with (out/"raw_runs.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields); writer.writeheader(); writer.writerows(rows)
    (out/"summary.json").write_text(json.dumps({
        "metadata":{"python":platform.python_version(),"platform":platform.platform(),
                    "note":"Quantum entries are classical emulation, not QPU execution.",
                    "seeds":args.seeds,"train_size":args.train_size,"test_size":args.test_size,
                    "epochs":args.epochs,"shots":args.shots},
        "summary":summary,
        "factorial_interactions":interactions
    }, indent=2), encoding="utf-8")
    print(json.dumps({"raw_runs":len(rows),"summary_groups":len(summary),"factorial_interactions":interactions,
                      "output":str(out.resolve()),
                      "best_accuracy":sorted(summary,key=lambda x:x["accuracy_mean"],reverse=True)[:5]},indent=2))


if __name__ == "__main__":
    main()
