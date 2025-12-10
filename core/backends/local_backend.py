# core/backends/local_backend.py
from typing import Any, Tuple
import random
import math

class LocalBackend:
    """Pure Python simulation of qubit preparation and measurement."""
    
    def __init__(self, noise_p: float = 0.0):
        self.noise_p = noise_p
    
    def prepare(self, bit: int, basis: int) -> Tuple[int, int]:
        """
        Prepare a classical representation of a qubit state.
        Returns (bit, basis) tuple to match eavesdropper expectations.

        Basis mapping:
        0 = Z-basis (computational): |0>, |1>
        1 = X-basis (Hadamard): |+>, |->
        2 = Y-basis (Diagonal): |+i>, |-i>
        """
        return (bit, basis)
    
    def measure(self, state: Any, basis: int) -> int:
        """
        Simulate measurement in the given basis.
        - If bases match: return the prepared bit (with possible noise)
        - If bases don't match: return random bit (50/50)

        Y-basis implementation:
        - Y-basis states are: |+i> = (|0> + i|1>)/√2 and |-i> = (|0> - i|1>)/√2
        - These are related to Z and X bases through phase rotations.
        """
        prepared_bit, prepared_basis = state
        
        # Apply noise
        if random.random() < self.noise_p:
            prepared_bit = 1 - prepared_bit
        
        # Exact basis match: deterministic measurement
        # Measurement outcome
        if prepared_basis == basis:
            # Matching basis: get correct result
            return prepared_bit
        
        # Different bases: Quantum mechanical probabilities
        # These probabilities come from quantum state overlaps
        if prepared_basis == 0 and basis == 1:  # Z→X
            # |0⟩ or |1⟩ measured in X-basis: 50/50
            return random.randint(0, 1)  # Z to X: 50/50
        
        elif prepared_basis == 1 and basis == 0:  # X→Z
            # |+⟩ or |-⟩ measured in Z-basis: 50/50
            return random.randint(0, 1)  # X to Z: 50/50
        
        elif prepared_basis == 0 and basis == 2:  # Z→Y
            # |0⟩ or |1⟩ measured in Y-basis: 50/50
            return random.randint(0, 1)  # Z to Y: 50/50
        
        elif prepared_basis == 2 and basis == 0:  # Y→Z
            # |+i⟩ or |-i⟩ measured in Z-basis: 50/50
            return random.randint(0, 1)  # Y to Z: 50/50
        
        elif prepared_basis == 1 and basis == 2:  # X→Y
            # |+⟩ or |-⟩ measured in Y-basis
            # These bases are related by a 90° rotation
            # For simplicity in classical simulation: 50/50
            return random.randint(0, 1)  # X to Y: 50/50
        
        elif prepared_basis == 2 and basis == 1:  # Y→X
            # |+i⟩ or |-i⟩ measured in X-basis: 50/50
            return random.randint(0, 1)  # Y to X: 50/50
        
        else:
            # Mismatched basis: random outcome
            return random.randint(0, 1)