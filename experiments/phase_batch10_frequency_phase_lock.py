"""Batch 10: reproducible frequency-response and phase-lock benchmark.

Classical numerical oscillator-network simulation; not quantum hardware or
evidence of quantum advantage. Compares all-to-all and ring coupling under
identical intrinsic frequencies and initial phases.
"""
import csv
import json
import math
import platform
import sys
import time
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parent
SEED = 20261209
N = 48
DT = 0.01
STEPS = 6000
TRANSIENT = 3000
COUPLINGS = [0.0, 0.1, 0.2, 0.35, 0.5, 0.7, 1.0]
MASTER_DETUNINGS = np.linspace(-1.0, 1.0, 41)
ADLER_K = 0.6
LOCK_R_THRESHOLD = 0.80
LOCK_FREQ_STD_THRESHOLD = 0.08


def order_parameter(theta):
    return float(abs(np.mean(np.exp(1j * theta))))


def rhs(theta, omega, coupling, geometry):
    delta = theta[None, :] - theta[:, None]
    if geometry == "all_to_all":
        return omega + coupling * np.mean(np.sin(delta), axis=1)
    if geometry == "ring":
        return omega + 0.5 * coupling * (
            np.sin(np.roll(theta, 1) - theta)
            + np.sin(np.roll(theta, -1) - theta)
        )
    raise ValueError(geometry)


def simulate(omega, initial, coupling, geometry):
    theta = initial.copy()
    coherence = []
    phase_history = []
    for step in range(STEPS):
        # RK4 integration keeps the comparison stable at the chosen time step.
        k1 = rhs(theta, omega, coupling, geometry)
        k2 = rhs(theta + 0.5 * DT * k1, omega, coupling, geometry)
        k3 = rhs(theta + 0.5 * DT * k2, omega, coupling, geometry)
        k4 = rhs(theta + DT * k3, omega, coupling, geometry)
        theta += (DT / 6.0) * (k1 + 2*k2 + 2*k3 + k4)
        if step >= TRANSIENT and step % 10 == 0:
            coherence.append(order_parameter(theta))
            phase_history.append(theta.copy())
    history = np.asarray(phase_history)
    # Estimate each oscillator's mean angular frequency from unwrapped phase.
    sample_times = np.arange(history.shape[0]) * (10 * DT)
    slopes = np.polyfit(sample_times, np.unwrap(history, axis=0), 1)[0]
    return float(np.mean(coherence)), float(np.std(slopes)), float(np.mean(slopes))


def adler_capture(detuning, coupling):
    # Integrate d(phi)/dt = detuning - K sin(phi), then test residual drift.
    phi = 0.0
    dt = 0.005
    values = []
    for step in range(12000):
        f = detuning - coupling * math.sin(phi)
        phi += dt * f
        if step >= 6000 and step % 20 == 0:
            values.append(phi)
    drift = abs((values[-1] - values[0]) / ((len(values)-1) * 20 * dt))
    return drift < 0.015, drift


started = time.time()
rng = np.random.default_rng(SEED)
omega = rng.normal(0.0, 0.35, N)
initial = rng.uniform(-math.pi, math.pi, N)
rows = []
checks = []

for geometry in ("all_to_all", "ring"):
    for coupling in COUPLINGS:
        coherence, freq_std, mean_freq = simulate(
            omega, initial, coupling, geometry
        )
        locked = coherence >= LOCK_R_THRESHOLD and freq_std <= LOCK_FREQ_STD_THRESHOLD
        rows.append({
            "geometry": geometry,
            "coupling": coupling,
            "mean_phase_coherence": coherence,
            "mean_frequency_rad_s": mean_freq,
            "oscillator_frequency_std_rad_s": freq_std,
            "frequency_locked": locked,
        })
        checks.extend([
            math.isfinite(coherence) and 0.0 <= coherence <= 1.0,
            math.isfinite(freq_std) and freq_std >= 0.0,
            math.isfinite(mean_freq),
        ])

adler_rows = []
for detuning in MASTER_DETUNINGS:
    locked, drift = adler_capture(float(detuning), ADLER_K)
    adler_rows.append({
        "detuning": float(detuning),
        "coupling": ADLER_K,
        "locked": locked,
        "residual_phase_drift_rad_s": drift,
    })

capture_min = min(r["detuning"] for r in adler_rows if r["locked"])
capture_max = max(r["detuning"] for r in adler_rows if r["locked"])
# For Adler's equation the theoretical capture interval is |detuning| <= K.
capture_boundary_error = max(abs(capture_min + ADLER_K), abs(capture_max - ADLER_K))
checks.extend([
    capture_min < 0.0 < capture_max,
    capture_boundary_error <= 0.08,
    all(r["residual_phase_drift_rad_s"] >= 0.0 for r in adler_rows),
])

report = {
    "title": "HeavenzFire Batch 10 - frequency response and phase-lock benchmark",
    "status": "PASS" if all(checks) else "FAIL",
    "seed": SEED,
    "network": {"oscillators": N, "intrinsic_frequency_distribution": "Normal(0, 0.35 rad/s)", "dt": DT, "steps": STEPS, "transient_steps_discarded": TRANSIENT},
    "lock_definition": {"mean_phase_coherence_min": LOCK_R_THRESHOLD, "oscillator_frequency_std_rad_s_max": LOCK_FREQ_STD_THRESHOLD},
    "coupling_sweep": COUPLINGS,
    "geometries": ["all_to_all", "ring"],
    "network_results": rows,
    "adler_frequency_capture": {
        "equation": "dphi/dt = detuning - K*sin(phi)",
        "coupling": ADLER_K,
        "theoretical_capture_interval": [-ADLER_K, ADLER_K],
        "observed_capture_interval": [capture_min, capture_max],
        "boundary_max_abs_error": capture_boundary_error,
        "sweep": adler_rows,
    },
    "checks_passed": int(sum(checks)),
    "checks_total": len(checks),
    "elapsed_seconds": round(time.time() - started, 3),
    "python": sys.version,
    "platform": platform.platform(),
    "numpy": np.__version__,
    "limitations": [
        "Classical deterministic/stochastic numerical oscillator model only; no physical oscillator hardware.",
        "The Kuramoto network is a simplified phase-only model, not a quantum circuit or quantum device.",
        "A successful phase-lock test does not demonstrate quantum advantage.",
        "Geometry comparisons are model- and parameter-dependent; no universal superiority is implied.",
        "Lock thresholds are predeclared engineering diagnostics, not a proof of global asymptotic stability.",
    ],
}
report_path = OUT / "phase-batch10-frequency-phase-lock-report.json"
csv_path = OUT / "phase-batch10-frequency-phase-lock.csv"
report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
with csv_path.open("w", newline="", encoding="utf-8") as handle:
    writer = csv.DictWriter(handle, fieldnames=list(rows[0].keys()))
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps({
    "status": report["status"],
    "checks_passed": report["checks_passed"],
    "checks_total": report["checks_total"],
    "network_results": rows,
    "adler_capture_interval": [capture_min, capture_max],
    "theoretical_capture_interval": [-ADLER_K, ADLER_K],
    "report": report_path.name,
    "csv": csv_path.name,
    "elapsed_seconds": report["elapsed_seconds"],
}, indent=2))
raise SystemExit(0 if report["status"] == "PASS" else 1)
