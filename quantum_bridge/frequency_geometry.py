"""Frequency-domain and geometric feature maps for 2D learning tasks.

These are deterministic classical feature transforms used before the
project's state-vector/finite-shot emulator. They are not hardware circuits.
"""
from __future__ import annotations

import math
from collections.abc import Sequence


def _rows(samples: Sequence[Sequence[float]]) -> list[list[float]]:
    if not samples:
        raise ValueError("samples must contain at least one row")
    rows = []
    width = None
    for row in samples:
        if len(row) != 2:
            raise ValueError("frequency_geometry encoders require exactly 2 features")
        values = [float(v) for v in row]
        if not all(math.isfinite(v) for v in values):
            raise ValueError("features must be finite")
        rows.append(values)
    return rows


def _harmonics(harmonics: Sequence[int]) -> tuple[int, ...]:
    values = tuple(harmonics)
    if not values:
        raise ValueError("harmonics must not be empty")
    if any(isinstance(k, bool) or not isinstance(k, int) or k < 1 for k in values):
        raise ValueError("harmonics must be positive integers")
    if len(set(values)) != len(values):
        raise ValueError("harmonics must be unique")
    return values


def frequency_encode(
    samples: Sequence[Sequence[float]],
    *,
    period: float = 2.0,
    harmonics: Sequence[int] = (1, 2),
) -> list[list[float]]:
    """Encode each coordinate with sine/cosine channels at selected harmonics."""
    if not math.isfinite(float(period)) or period <= 0:
        raise ValueError("period must be finite and positive")
    selected = _harmonics(harmonics)
    output = []
    for x, y in _rows(samples):
        encoded = []
        for value in (x, y):
            phase = 2.0 * math.pi * (value % period) / period
            for k in selected:
                encoded.extend((math.sin(k * phase), math.cos(k * phase)))
        output.append(encoded)
    return output


def geometric_encode(
    samples: Sequence[Sequence[float]],
    *,
    radial_period: float = 2.0,
    radial_harmonics: Sequence[int] = (1, 2, 3),
    include_radius: bool = True,
) -> list[list[float]]:
    """Polar map: radial Fourier spectrum plus angular direction channels.

    The radial spectrum captures distance from the origin; the angle pair
    preserves orientation. This is not translation invariant and callers
    should standardize/center coordinates using training data only.
    """
    if not math.isfinite(float(radial_period)) or radial_period <= 0:
        raise ValueError("radial_period must be finite and positive")
    selected = _harmonics(radial_harmonics)
    output = []
    for x, y in _rows(samples):
        radius = math.hypot(x, y)
        angle = math.atan2(y, x)
        radial_phase = 2.0 * math.pi * (radius % radial_period) / radial_period
        encoded = []
        if include_radius:
            encoded.append(radius)
        for k in selected:
            encoded.extend((math.sin(k * radial_phase), math.cos(k * radial_phase)))
        encoded.extend((math.sin(angle), math.cos(angle)))
        output.append(encoded)
    return output
