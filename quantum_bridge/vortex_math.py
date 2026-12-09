"""Vortex-style modular arithmetic and periodic feature maps.

This formalizes the base-10 digital-root pattern: repeated doubling modulo 9
yields 1, 2, 4, 8, 7, 5; 3 and 6 form a separate two-cycle; and 9 is the
nonzero digital-root representative of 0 modulo 9. These are ordinary
modular-arithmetic/Fourier constructions, not evidence of a physical vortex
or quantum effect.

The embedding is optional. Its usefulness must be measured against matched
baselines; inputs should be scaled deliberately because period 9 is a
modeling choice, not a universal law.
"""
from __future__ import annotations

import math
from collections.abc import Sequence

VORTEX_ORBIT = (1, 2, 4, 8, 7, 5)


def digital_root(value: int) -> int:
    """Return the base-10 digital root; zero maps to 0, nonzero multiples of 9 to 9."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("value must be an integer")
    magnitude = abs(value)
    if magnitude == 0:
        return 0
    residue = magnitude % 9
    return residue if residue else 9


def modular_orbit(seed: int = 1, *, multiplier: int = 2, modulus: int = 9) -> tuple[int, ...]:
    """Return distinct values in x -> multiplier*x (mod modulus), starting at seed."""
    for name, value in (("seed", seed), ("multiplier", multiplier), ("modulus", modulus)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(name + " must be an integer")
    if modulus < 2:
        raise ValueError("modulus must be at least 2")
    value = seed % modulus
    seen = set()
    orbit = []
    while value not in seen:
        seen.add(value)
        orbit.append(value)
        value = (multiplier * value) % modulus
    return tuple(orbit)


def vortex_embedding(value: float, *, period: float = 9.0,
                    harmonics: Sequence[int] = VORTEX_ORBIT) -> list[float]:
    """Encode one scalar as sine/cosine pairs over the doubling-orbit harmonics."""
    if isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError("value must be a finite real number")
    if isinstance(period, bool) or not math.isfinite(float(period)) or period <= 0:
        raise ValueError("period must be finite and positive")
    if not harmonics:
        raise ValueError("harmonics must not be empty")
    normalized = []
    for harmonic in harmonics:
        if isinstance(harmonic, bool) or not isinstance(harmonic, int):
            raise TypeError("harmonics must contain integers")
        if not 1 <= harmonic < 9:
            raise ValueError("harmonics must be in [1, 8]")
        normalized.append(harmonic)
    phase = 2.0 * math.pi * (float(value) % float(period)) / float(period)
    features = []
    for harmonic in normalized:
        angle = harmonic * phase
        features.extend((math.sin(angle), math.cos(angle)))
    return features


def vortex_transform(samples: Sequence[Sequence[float]], *, period: float = 9.0,
                     harmonics: Sequence[int] = VORTEX_ORBIT,
                     include_original: bool = True) -> list[list[float]]:
    """Apply the periodic embedding independently to each scalar in each row."""
    if not samples:
        raise ValueError("samples must contain at least one row")
    rows = []
    width = None
    for row in samples:
        if not row:
            raise ValueError("sample rows must not be empty")
        values = [float(value) for value in row]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("sample values must be finite")
        if width is None:
            width = len(values)
        elif len(values) != width:
            raise ValueError("sample rows must have equal width")
        encoded = []
        for value in values:
            encoded.extend(vortex_embedding(value, period=period, harmonics=harmonics))
        rows.append((values[:] if include_original else []) + encoded)
    return rows