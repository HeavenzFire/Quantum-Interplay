"""Vortex-style modular arithmetic and compact periodic feature maps.

Repeated doubling modulo 9 yields the orbit (1, 2, 4, 8, 7, 5). In a
Fourier embedding, frequencies k and 9-k are conjugate pairs: they encode
the same sine/cosine information with a sign flip. We therefore use the
three nonredundant representatives (1, 2, 4) by default.

These are ordinary modular-arithmetic/Fourier constructions, not evidence
of a physical vortex or quantum effect. Their usefulness must be measured
against matched baselines; period 9 is a modeling choice.
"""
from __future__ import annotations
import math
from collections.abc import Sequence

VORTEX_ORBIT = (1, 2, 4, 8, 7, 5)
VORTEX_FREQUENCIES = (1, 2, 4)

def digital_root(value: int) -> int:
    """Return the base-10 digital root; zero maps to 0, nonzero multiples of 9 to 9."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError("value must be an integer")
    magnitude = abs(value)
    if magnitude == 0: return 0
    residue = magnitude % 9
    return residue if residue else 9

def modular_orbit(seed: int = 1, *, multiplier: int = 2, modulus: int = 9) -> tuple[int, ...]:
    """Return distinct values in x -> multiplier*x (mod modulus), starting at seed."""
    for name, value in (("seed", seed), ("multiplier", multiplier), ("modulus", modulus)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise TypeError(name + " must be an integer")
    if modulus < 2: raise ValueError("modulus must be at least 2")
    value, seen, orbit = seed % modulus, set(), []
    while value not in seen:
        seen.add(value); orbit.append(value)
        value = (multiplier * value) % modulus
    return tuple(orbit)

def _phase(value: float, period: float) -> float:
    if isinstance(value, bool) or not math.isfinite(float(value)):
        raise ValueError("value must be a finite real number")
    if isinstance(period, bool) or not math.isfinite(float(period)) or float(period) <= 0:
        raise ValueError("period must be finite and positive")
    return 2.0 * math.pi * (float(value) % float(period)) / float(period)

def _validate_harmonics(harmonics: Sequence[int]) -> list[int]:
    if not harmonics: raise ValueError("harmonics must not be empty")
    normalized = []
    for harmonic in harmonics:
        if isinstance(harmonic, bool) or not isinstance(harmonic, int):
            raise TypeError("harmonics must contain integers")
        if not 1 <= harmonic < 9: raise ValueError("harmonics must be in [1, 8]")
        normalized.append(harmonic)
    return normalized

def vortex_embedding(value: float, *, period: float = 9.0,
                    harmonics: Sequence[int] = VORTEX_FREQUENCIES) -> list[float]:
    """Return nonredundant sine/cosine Fourier pairs for the modular orbit."""
    phase = _phase(value, period)
    features = []
    for harmonic in _validate_harmonics(harmonics):
        angle = harmonic * phase
        features.extend((math.sin(angle), math.cos(angle)))
    return features

def vortex_projection(value: float, *, period: float = 9.0,
                      harmonics: Sequence[int] = VORTEX_FREQUENCIES) -> list[float]:
    """Compress all selected harmonics to a normalized 2D circular projection."""
    phase = _phase(value, period)
    selected = _validate_harmonics(harmonics)
    sine = sum(math.sin(k * phase) for k in selected) / math.sqrt(len(selected))
    cosine = sum(math.cos(k * phase) for k in selected) / math.sqrt(len(selected))
    return [sine, cosine]

def vortex_transform(samples: Sequence[Sequence[float]], *, period: float = 9.0,
                     harmonics: Sequence[int] = VORTEX_FREQUENCIES,
                     include_original: bool = True) -> list[list[float]]:
    """Append the full nonredundant periodic embedding for each scalar in each row."""
    if not samples: raise ValueError("samples must contain at least one row")
    rows, width = [], None
    for row in samples:
        if not row: raise ValueError("sample rows must not be empty")
        values = [float(value) for value in row]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("sample values must be finite")
        if width is None: width = len(values)
        elif len(values) != width: raise ValueError("sample rows must have equal width")
        encoded = []
        for value in values:
            encoded.extend(vortex_embedding(value, period=period, harmonics=harmonics))
        rows.append((values[:] if include_original else []) + encoded)
    return rows

def vortex_project(samples: Sequence[Sequence[float]], *, period: float = 9.0,
                   harmonics: Sequence[int] = VORTEX_FREQUENCIES,
                   include_original: bool = True) -> list[list[float]]:
    """Append a compact two-value projection per scalar; useful for qubit-limited models."""
    if not samples: raise ValueError("samples must contain at least one row")
    rows, width = [], None
    for row in samples:
        if not row: raise ValueError("sample rows must not be empty")
        values = [float(value) for value in row]
        if not all(math.isfinite(value) for value in values):
            raise ValueError("sample values must be finite")
        if width is None: width = len(values)
        elif len(values) != width: raise ValueError("sample rows must have equal width")
        encoded = []
        for value in values:
            encoded.extend(vortex_projection(value, period=period, harmonics=harmonics))
        rows.append((values[:] if include_original else []) + encoded)
    return rows