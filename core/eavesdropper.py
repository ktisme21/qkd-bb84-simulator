# core/eavesdropper.py
import random

class RandomInterceptResend:
    """
    Eve picks a random basis (0..k-1), measures, then re-prepares in that basis.
    Returns (new_state, eve_used_correct_basis)
    """
    def __init__(self, k_bases: int = 2):
        if k_bases not in (2, 3):
            raise ValueError("k_bases must be 2 or 3")
        self.k = k_bases

    def intercept(self, state):
        bit, a_basis = state
        eve_basis = random.randint(0, self.k - 1)
        # Eve's measurement
        if eve_basis == a_basis:
            eve_bit = bit
            ok = True
        else:
            eve_bit = random.randint(0, 1)
            ok = False
        # Eve resends what she got, in her basis
        return (eve_bit, eve_basis), ok
