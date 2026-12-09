"""Quantum Bridge research package (classical emulation only)."""
from .core import Circuit, simulate_statevector
from .hybrid import ReuploadingQuantumHybrid
__all__ = ["Circuit", "simulate_statevector", "ReuploadingQuantumHybrid"]

from .optimizers import fit_spsa
from .vortex_math import VORTEX_ORBIT, digital_root, modular_orbit, vortex_embedding, vortex_transform
__all__.extend(["fit_spsa", "VORTEX_ORBIT", "digital_root", "modular_orbit", "vortex_embedding", "vortex_transform"])
