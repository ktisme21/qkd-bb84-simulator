
from dataclasses import dataclass
import random

@dataclass
class LocalBackend:
    noise_p: float = 0.0  # probability a measured bit flips due to channel noise

    def prepare(self, bit: int, basis: int):
        return (bit, basis)

    def measure(self, state, basis: int) -> int:
        bit, a_basis = state
        out = bit if a_basis == basis else random.randint(0, 1)
        # apply noise flip with probability noise_p
        if self.noise_p > 0.0 and random.random() < self.noise_p:
            out ^= 1
        return out

class LocalBackend:
    """
    Pure-Python BB84 backend:
    - prepare() encodes a classical (bit, basis) as a tuple (bit, basis)
    - measure(): if bases match → returns the encoded bit; else random {0,1}
    """
    def prepare(self, bit: int, basis: int):
        return (bit, basis)

    def measure(self, state, basis: int) -> int:
        bit, a_basis = state
        if a_basis == basis:
            return bit
        return random.randint(0, 1)
