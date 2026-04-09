# core/bb84_core.py
from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Protocol, Tuple, Any, Dict
import os
import hashlib
import random

# -------------------------
# Interfaces (protocols)
# -------------------------

class Backend(Protocol):
    """
    Minimal backend interface.
    A concrete backend should simulate/realize qubit prep & measurement.
    """
    def prepare(self, bit: int, basis: int) -> Any:
        """Return a 'state' prepared for (bit,basis)."""
        ...

    def measure(self, state: Any, basis: int) -> int:
        """Measure 'state' in 'basis' and return a classical bit {0,1}."""
        ...


class Eve(Protocol):
    """
    Minimal eavesdropper interface.
    Should return a collapsed/re-prepared state, and whether Eve used the correct basis.
    """
    def intercept(self, state: Any) -> Tuple[Any, bool]:
        ...


# -------------------------
# Helpers
# -------------------------

BASIS_Z = 0  # rectilinear (Z)
BASIS_X = 1  # diagonal (X)
BASIS_Y = 2  # optional third basis if you extend experiments

_rng = random.Random()  # deterministic if you set seed via set_seed

def set_seed(seed: Optional[int] = None) -> None:
    """
    Set a deterministic seed for reproducibility.
    If seed is None, uses os.urandom-derived randomness (non-deterministic).
    """
    if seed is None:
        # re-seed with system entropy
        _rng.seed(int.from_bytes(os.urandom(8), "big"))
    else:
        _rng.seed(seed)


# -------------------------
# API: required functions
# -------------------------

def generate_bits(n: int) -> List[int]:
    """Return n random bits (0/1)."""
    if n <= 0:
        return []
    return [_rng.randint(0, 1) for _ in range(n)]


def generate_bases(n: int, k: int = 2) -> List[int]:
    """
    Return n random bases.
    k=2 -> choose from {Z(0), X(1)}
    k=3 -> choose from {Z(0), X(1), Y(2)}  (if you extend)
    """
    if k not in (2, 3):
        raise ValueError("k must be 2 or 3")
    if n <= 0:
        return []
    upper = k - 1
    return [_rng.randint(0, upper) for _ in range(n)]


@dataclass
class EncodeMeasureResult:
    alice_raw: List[int]      # Alice's original raw bits (for record)
    bob_raw: List[int]        # Bob's measurement results (pre-sifting)
    kept_mask: List[bool]     # True where bases matched
    eve_log: Optional[List[bool]]  # True where Eve used correct basis (if provided), else None


def encode_and_measure(
    bits: List[int],
    alice_bases: List[int],
    bob_bases: List[int],
    backend: Backend,
    eve: Optional[Eve] = None,
) -> EncodeMeasureResult:
    """
    Core BB84 pipeline (single pass):
      1) Alice prepares qubits for each (bit, basis)
      2) (Optional) Eve intercepts, measures, and re-prepares (intercept-resend)
      3) Bob measures in his basis
      4) Keep positions where bases matched
    """
    n = len(bits)
    if not (len(alice_bases) == len(bob_bases) == n):
        raise ValueError("Length mismatch among bits/bases.")

    alice_raw: List[int] = [0] * n
    bob_raw: List[int] = [0] * n
    kept_mask: List[bool] = [False] * n
    eve_log: Optional[List[bool]] = [False] * n if eve is not None else None

    for i in range(n):
        a_bit = bits[i]
        a_basis = alice_bases[i]
        b_basis = bob_bases[i]

        # Alice prepares state
        state = backend.prepare(a_bit, a_basis)

        # Eve intercepts (optional)
        if eve is not None:
            state, eve_ok = eve.intercept(state)
            eve_log[i] = bool(eve_ok)

        # Bob measures
        b_bit = backend.measure(state, b_basis)

        alice_raw[i] = a_bit
        bob_raw[i] = b_bit
        kept_mask[i] = (a_basis == b_basis)

    return EncodeMeasureResult(alice_raw, bob_raw, kept_mask, eve_log)

def apply_error_correction(
    alice_bits: List[int],
    bob_bits: List[int],
    qber_value: float,
    method: str = "cascade"
) -> Tuple[List[int], List[int], int]:
    """
    Apply error correction to reconcile Alice and Bob's keys.
    
    Args:
        alice_bits: Alice's sifted key
        bob_bits: Bob's sifted key (may have errors)
        qber_value: Measured QBER for parameter selection
        method: Error correction method ("cascade" or "none")
    
    Returns:
        Tuple of (alice_corrected, bob_corrected, leaked_bits)
    """
    try:
        from core.error_correction import error_correction
        return error_correction(alice_bits, bob_bits, qber_value, method)
    except ImportError:
        # Fallback if error_correction module not available
        return alice_bits.copy(), bob_bits.copy(), 0
    
def sift_keys(
    alice_bases: List[int],
    bob_bases: List[int],
    bits_pair: Tuple[List[int], List[int]],
) -> Tuple[List[int], List[int]]:
    """
    Keep only positions where bases matched for both parties.
    bits_pair = (alice_raw_bits, bob_raw_bits) as produced pre-sifting.
    """
    a_raw, b_raw = bits_pair
    if not (len(a_raw) == len(b_raw) == len(alice_bases) == len(bob_bases)):
        raise ValueError("Length mismatch in sifting.")

    a_sifted: List[int] = []
    b_sifted: List[int] = []
    for i in range(len(a_raw)):
        if alice_bases[i] == bob_bases[i]:
            a_sifted.append(a_raw[i])
            b_sifted.append(b_raw[i])

    return a_sifted, b_sifted


def qber(sifted_a: List[int], sifted_b: List[int]) -> float:
    """
    Quantum Bit Error Rate: (# mismatches) / (len of sifted).
    Returns 0.0 if no sifted bits (to avoid ZeroDivisionError).
    """
    if len(sifted_a) != len(sifted_b):
        raise ValueError("Sifted key length mismatch.")
    L = len(sifted_a)
    if L == 0:
        return 0.0
    mismatches = sum(1 for x, y in zip(sifted_a, sifted_b) if x != y)
    return mismatches / L


def info_leakage(kept_mask: List[bool], eve_log: Optional[List[bool]]) -> float:
    """
    Simple information-leakage estimate:
    Fraction of kept positions where Eve used the correct basis.
    If no Eve log, returns 0.0.
    """
    if eve_log is None:
        return 0.0
    if len(kept_mask) != len(eve_log):
        raise ValueError("Length mismatch between kept_mask and eve_log.")

    kept_idxs = [i for i, keep in enumerate(kept_mask) if keep]
    if not kept_idxs:
        return 0.0
    hits = sum(1 for i in kept_idxs if eve_log[i])
    return hits / len(kept_idxs)


def privacy_amplify(
    bits: List[int],
    target_len: Optional[int] = None,
    method: str = "truncate",
) -> List[int]:
    """
    Very simple privacy amplification:
      - 'truncate': keep first target_len bits (default to half length if None)
      - 'hash'    : SHA-256 over bytes, then expand to target_len bits (default to 256)
    NOTE: This is a teaching-level placeholder, not production PA.
    """
    if not bits:
        return []

    if method not in ("truncate", "hash"):
        raise ValueError("method must be 'truncate' or 'hash'")

    if method == "truncate":
        if target_len is None:
            target_len = max(0, len(bits) // 2)
        return bits[:target_len]

    # method == "hash"
    if target_len is None:
        target_len = 256  # default output length in bits

    # pack bits into bytes
    by = _bits_to_bytes(bits)
    digest = hashlib.sha256(by).digest()  # 25

    # Convert digest to bits
    hash_bits = []
    for byte in digest:
        for i in range(7, -1, -1):
            hash_bits.append((byte >> i) & 1)

    # Expand if needed
    if len(hash_bits) < target_len:
        # Keep hashing until we have enough bits
        temp = by
        while len(hash_bits) < target_len:
            temp = hashlib.sha256(temp).digest()
            for byte in temp:
                for i in range(7, -1, -1):
                    hash_bits.append((byte >> i) & 1)
                    if len(hash_bits) >= target_len:
                        break
                if len(hash_bits) >= target_len:
                    break

    return hash_bits[:target_len]


def _bits_to_bytes(bits: List[int]) -> bytes:
    """Helper: convert list of bits to bytes."""
    # Pad to multiple of 8
    padded = bits + [0] * ((-len(bits)) % 8)
    
    result = []
    for i in range(0, len(padded), 8):
        byte_val = 0
        for j in range(8):
            byte_val = (byte_val << 1) | padded[i + j]
        result.append(byte_val)
    
    return bytes(result)