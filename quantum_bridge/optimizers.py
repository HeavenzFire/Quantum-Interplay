"""Hybrid quantum-SPSA / analytical-classical optimizer.

Only circuit parameters are perturbed by SPSA. The linear readout head is
updated from the averaged feature vectors already returned by the plus/minus
circuit evaluations, so the head update adds no circuit evaluations.

Finite-shot feature estimates remain noisy; "analytical" here means the
logistic-head derivative is exact conditional on those measured features.
This module currently runs through the project's classical emulator.
"""
import math
import random
from collections.abc import Sequence


def _sigmoid(value: float) -> float:
    if value >= 0.0:
        z = math.exp(-min(value, 700.0))
        return 1.0 / (1.0 + z)
    z = math.exp(max(value, -700.0))
    return z / (1.0 + z)


def _logistic_loss(logit: float, target: float) -> float:
    probability = min(max(_sigmoid(logit), 1e-12), 1.0 - 1e-12)
    return -(target * math.log(probability) +
             (1.0 - target) * math.log(1.0 - probability))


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
    head_learning_rate: float = 0.1,
    head_momentum: float = 0.0,
) -> dict:
    """Train with quantum-only SPSA and a zero-extra-circuit logistic head.

    For N examples, one SPSA direction evaluates N plus and N minus circuits
    per epoch (2*N circuit evaluations), independent of quantum parameter
    count. The classical head gradient is calculated from the mean of each
    example's plus/minus measured features and costs zero additional circuits.

    The feature estimates can still contain finite-shot sampling noise. The
    head gradient is exact only conditional on those estimates. This function
    counts circuit evaluations, not backend submissions or physical energy.
    """
    if not hasattr(model, "_params") or not hasattr(model, "_set_params"):
        raise TypeError("model must expose _params and _set_params")
    targets = model._dataset(samples, labels)
    if isinstance(epochs, bool) or not isinstance(epochs, int) or epochs < 1:
        raise ValueError("epochs must be a positive integer")
    for name, value in (("a", a), ("c", c), ("alpha", alpha),
                        ("gamma", gamma), ("head_learning_rate", head_learning_rate),
                        ("head_momentum", head_momentum)):
        if not math.isfinite(float(value)) or value <= 0 and name != "head_momentum":
            raise ValueError(name + " must be finite and positive")
    if not 0.0 <= head_momentum < 1.0:
        raise ValueError("head_momentum must be in [0, 1)")
    if isinstance(min_shots, bool) or not isinstance(min_shots, int) or min_shots < 1:
        raise ValueError("min_shots must be a positive integer")

    original_shots = model.shots
    target_max_shots = max_shots if max_shots is not None else (
        original_shots if original_shots is not None else 1024
    )
    if (isinstance(target_max_shots, bool) or not isinstance(target_max_shots, int)
            or target_max_shots < min_shots):
        raise ValueError("max_shots must be an integer >= min_shots")
    if original_shots is not None and original_shots < 1:
        raise ValueError("model.shots must be positive or None")

    n = len(samples)
    q_params = list(model._params())
    q_count = len(q_params)
    expected_q_count = 2 * model.depth * model.num_features + model.num_features
    if q_count != expected_q_count:
        raise ValueError("model quantum parameter layout does not match expected count")

    weights = list(model.weights)
    bias = float(model.bias)
    if len(weights) != model.num_features:
        raise ValueError("model classical head has the wrong feature count")

    rng = random.Random(seed)
    head_velocity_w = [0.0] * model.num_features
    head_velocity_b = 0.0
    total_circuits = 0
    total_shots = 0
    shots_by_epoch = []
    history = []
    fixed_max_shots_reference = 0
    parameter_shift_reference = 0
    quantum_parameter_count = q_count

    try:
        for k in range(1, epochs + 1):
            progress = k / epochs
            scheduled = round(
                min_shots + (target_max_shots - min_shots) * (progress ** 1.5)
            )
            model.shots = max(min_shots, min(target_max_shots, scheduled))
            shots = model.shots
            shots_by_epoch.append(shots)

            ak = a / ((k + 10.0) ** alpha)
            ck = c / (k ** gamma)
            delta = [1.0 if rng.random() < 0.5 else -1.0 for _ in range(q_count)]
            plus = [v + ck * d for v, d in zip(q_params, delta)]
            minus = [v - ck * d for v, d in zip(q_params, delta)]

            def evaluate(candidate):
                model._set_params(candidate)
                feature_rows = []
                objective = 0.0
                for x, y in zip(samples, targets):
                    z = model._features(x)
                    feature_rows.append(z)
                    logit = bias + sum(w * f for w, f in zip(weights, z))
                    objective += _logistic_loss(logit, y)
                return objective / n, feature_rows

            loss_plus, z_plus = evaluate(plus)
            loss_minus, z_minus = evaluate(minus)
            total_circuits += 2 * n
            total_shots += 2 * n * shots
            fixed_max_shots_reference += 2 * n * target_max_shots
            parameter_shift_reference += 2 * quantum_parameter_count * n * shots

            # SPSA pseudo-gradient applies only to quantum circuit parameters.
            diff = (loss_plus - loss_minus) / (2.0 * ck)
            q_params = [v - ak * diff / d for v, d in zip(q_params, delta)]

            # Exact logistic-head gradient conditional on the already-measured
            # average features. No further model._features calls are made.
            grad_w = [0.0] * model.num_features
            grad_b = 0.0
            for y, zp, zm in zip(targets, z_plus, z_minus):
                z_mean = [(p + m) * 0.5 for p, m in zip(zp, zm)]
                logit = bias + sum(w * f for w, f in zip(weights, z_mean))
                residual = _sigmoid(logit) - y
                grad_b += residual / n
                for j, feature in enumerate(z_mean):
                    grad_w[j] += residual * feature / n

            # Optional momentum is applied only to the classical head.
            head_velocity_w = [
                head_momentum * v + g for v, g in zip(head_velocity_w, grad_w)
            ]
            head_velocity_b = head_momentum * head_velocity_b + grad_b
            weights = [
                w - head_learning_rate * v
                for w, v in zip(weights, head_velocity_w)
            ]
            bias -= head_learning_rate * head_velocity_b

            model._set_params(q_params)
            model.weights = list(weights)
            model.bias = float(bias)
            model.training_steps += 1
            history.append((loss_plus + loss_minus) * 0.5)
    finally:
        model.shots = original_shots

    baseline_circuits = epochs * n * 2 * quantum_parameter_count
    return {
        "history": history,
        "shots_by_epoch": shots_by_epoch,
        "total_circuits_run": total_circuits,
        "circuit_evaluations_per_step": 2 * n,
        "quantum_parameter_count": quantum_parameter_count,
        "classical_head_update": "analytical_from_averaged_measured_features",
        "classical_head_extra_circuits": 0,
        "head_learning_rate": head_learning_rate,
        "head_momentum": head_momentum,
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
