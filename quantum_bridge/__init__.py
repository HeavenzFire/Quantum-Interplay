"""Quantum Bridge research package (classical emulation only)."""
from .core import Circuit, simulate_statevector
from .hybrid import ReuploadingQuantumHybrid
__all__ = ["Circuit", "simulate_statevector", "ReuploadingQuantumHybrid"]

from .optimizers import fit_spsa
__all__.append('fit_spsa')
