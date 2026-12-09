"""SPSA with adaptive finite-shot scheduling for ReuploadingQuantumHybrid.

Circuit counts are per example: two perturbation circuits per sample per epoch.
The optimizer is compatible with the existing model's classical state-vector
emulator; it does not dispatch to quantum hardware.
"""
import math
import random
from collections.abc import Sequence


def fit_spsa(
    model,
    samples: Sequence[Sequence[float]],
    labels: Sequence[int],
    *,
    epochs: int = 150,
    a: float = 0.25,
    c: float = 0.12,
    alpha: float = 0.602,
    gamma: float = 0.101,
    min_shots: int = 64,
    max_shots: int | None = None,
    seed: int = 42,
) -> dict:
    """Train with simultaneous perturbations and an increasing shot schedule.

    For N examples, each epoch evaluates N plus-perturbation and N
    minus-perturbation circuits: 2*N circuit evaluations, independent of
    parameter count. Backend job submissions may be batchable; this function
    counts circuit evaluations, not network submissions or joules.

    If model.shots is None, max_shots defaults to 1024, so training uses
    finite-shot emulation and restores the original exact setting afterward.
    """
    if not hasattr(model, "_params") or not hasattr(model, "_set_params"):
        raise TypeError("model must expose _params and _set_params")
    targets = model._dataset(samples, labels)
    if isinstance(epochs, bool) or not isinstance(epochs, int) or epochs < 1:
        raise ValueError("epochs must be a positive integer")
    for name, value in (("a", a), ("c", c), ("alpha", alpha), ("gamma", gamma)):
        if not math.isfinite(float(value)) or value <= 0:
            raise ValueError(name + " must be finite and positive")
    if isinstance(min_shots, bool) or not isinstance(min_shots, int) or min_shots < 1:
        raise ValueError("min_shots must be a positive integer")
    original_shots = model.shots
    target_max_shots = max_shots if max_shots is not None else (
        original_shots if original_shots is not None else 1024
    )
    if isinstance(target_max_shots, bool) or not isinstance(target_max_shots, int) or target_max_shots < min_shots:
        raise ValueError("max_shots must be an integer >= min_shots")
    if original_shots is not None and original_shots < 1:
        raise ValueError("model.shots must be positive or None")

    rng = random.Random(seed)
    n = len(samples)
    quantum_parameter_count = 2 * model.depth * model.num_features + model.num_features
    total_circuits = 0
    total_shots = 0
    shots_by_epoch = []
    history = []
    fixed_max_shots_reference = 0
    parameter_shift_reference = 0
    params = model._params() + list(model.weights) + [float(model.bias)]

    try:
        for k in range(1, epochs + 1):
            progress = k / epochs
            scheduled = round(min_shots + (target_max_shots - min_shots) * (progress ** 1.5))
            model.shots = max(min_shots, min(target_max_shots, scheduled))
            shots = model.shots
            shots_by_epoch.append(shots)
            fixed_max_shots_reference += 2 * n * target_max_shots
            parameter_shift_reference += 2 * quantum_parameter_count * n * shots

            ak = a / ((k + 10.0) ** alpha)
            ck = c / (k ** gamma)
            delta = [1.0 if rng.random() < 0.5 else -1.0 for _ in params]
            plus = [v + ck * d for v, d in zip(params, delta)]
            minus = [v - ck * d for v, d in zip(params, delta)]

            def evaluate(candidate):
                qcount = len(model._params())
                model._set_params(candidate[:qcount])
                model.weights = list(candidate[qcount:qcount + model.num_features])
                model.bias = float(candidate[-1])
                total = 0.0
                for x, y in zip(samples, targets):
                    z = model._features(x)
                    logit = model.bias + sum(w * f for w, f in zip(model.weights, z))
                    p = 1.0 / (1.0 + math.exp(-max(min(logit, 700.0), -700.0)))
                    p = min(max(p, 1e-12), 1.0 - 1e-12)
                    total += -(y * math.log(p) + (1.0 - y) * math.log(1.0 - p))
                return total / n

            loss_plus = evaluate(plus)
            loss_minus = evaluate(minus)
            total_circuits += 2 * n
            total_shots += 2 * n * shots
            diff = (loss_plus - loss_minus) / (2.0 * ck)
            params = [v - ak * diff / d for v, d in zip(params, delta)]
            history.append((loss_plus + loss_minus) * 0.5)

            qcount = len(model._params())
            model._set_params(params[:qcount])
            model.weights = list(params[qcount:qcount + model.num_features])
            model.bias = float(params[-1])
            model.training_steps += 1
    finally:
        model.shots = original_shots

    baseline_circuits = epochs * n * 2 * quantum_parameter_count
    return {
        "history": history,
        "shots_by_epoch": shots_by_epoch,
        "total_circuits_run": total_circuits,
        "circuit_evaluations_per_step": 2 * n,
        "quantum_parameter_count": quantum_parameter_count,
        "baseline_parameter_shift_circuits": baseline_circuits,
        "circuit_evaluation_reduction_pct": round(
            100.0 * (1.0 - total_circuits / baseline_circuits), 2
        ) if baseline_circuits else 0.0,
        "total_shots_fired": total_shots,
        "fixed_max_shots_spsa_reference": fixed_max_shots_reference,
        "adaptive_shot_reduction_vs_fixed_max_pct": round(
            100.0 * (1.0 - total_shots / fixed_max_shots_reference), 2
        ) if fixed_max_shots_reference else 0.0,
        "parameter_shift_shot_reference_same_schedule": parameter_shift_reference,
        "shot_count_reduction_vs_parameter_shift_pct": round(
            100.0 * (1.0 - total_shots / parameter_shift_reference), 2
        ) if parameter_shift_reference else 0.0,
        "energy_measured": False,
        "execution_kind": "classical_emulation",
        "hardware_execution": False,
    }
