"""Quantum Bridge research package (classical emulation only)."""
from .core import Circuit, simulate_statevector
from .hybrid import ReuploadingQuantumHybrid
from .optimizers import fit_spsa
from .vortex_math import (
    VORTEX_ORBIT, VORTEX_FREQUENCIES, digital_root, modular_orbit,
    vortex_embedding, vortex_projection, vortex_transform, vortex_project,
)

__all__ = [
    "Circuit", "simulate_statevector", "ReuploadingQuantumHybrid", "fit_spsa",
    "VORTEX_ORBIT", "VORTEX_FREQUENCIES", "digital_root", "modular_orbit",
    "vortex_embedding", "vortex_projection", "vortex_transform", "vortex_project",
]