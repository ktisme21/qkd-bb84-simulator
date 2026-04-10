"""
test_bb84_core.py
Unit tests for core BB84 protocol properties.
Covers: bit/basis generation, sifting ratios, QBER calculation,
        privacy amplification, and noise model behaviour.
"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber
)
from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend


# ─────────────────────────────────────────────
# TEST 1: Bit Generation
# ─────────────────────────────────────────────
def test_bit_generation():
    """
    Verify that generate_bits produces a sequence of the correct length
    containing only valid bit values (0 or 1).
    """
    print("=" * 60)
    print("TEST 1: Bit Generation")
    print("=" * 60)

    set_seed(42)
    for n in [9, 16, 32, 64, 128]:
        bits = generate_bits(n)
        length_ok = len(bits) == n
        values_ok = all(b in (0, 1) for b in bits)
        status = "✓ PASS" if (length_ok and values_ok) else "✗ FAIL"
        print(f"n={n:4d}: length={len(bits)}, valid values={values_ok} {status}")


# ─────────────────────────────────────────────
# TEST 2: Basis Generation
# ─────────────────────────────────────────────
def test_basis_generation():
    """
    Verify that generate_bases produces the correct length and only
    valid basis indices (0..k-1) for both 2-basis and 3-basis modes.
    """
    print("=" * 60)
    print("TEST 2: Basis Generation")
    print("=" * 60)

    set_seed(42)
    for k in (2, 3):
        bases = generate_bases(1000, k=k)
        length_ok = len(bases) == 1000
        values_ok = all(b in range(k) for b in bases)
        status = "✓ PASS" if (length_ok and values_ok) else "✗ FAIL"
        print(f"k={k}: length={len(bases)}, valid values={values_ok} {status}")


# ─────────────────────────────────────────────
# TEST 3: Sifting Ratio
# ─────────────────────────────────────────────
def test_sifting_ratio():
    """
    Verify that basis reconciliation retains the expected fraction of qubits:
      - 2-basis: ~50% (tolerance ±5%)
      - 3-basis: ~33% (tolerance ±5%)
    """
    print("=" * 60)
    print("TEST 3: Sifting Ratio")
    print("=" * 60)

    set_seed(42)
    n = 10000
    backend = LocalBackend(noise_p=0.0)

    for k_bases, expected in [(2, 0.50), (3, 0.333)]:
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=k_bases)
        bob_bases = generate_bases(n, k=k_bases)

        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=None
        )

        a_sifted, _ = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
        ratio = len(a_sifted) / n
        is_valid = abs(ratio - expected) <= 0.05
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"k={k_bases}: Sifted ratio={ratio:.3f} (Expected ~{expected:.3f}) {status}")


# ─────────────────────────────────────────────
# TEST 4: QBER = 0 Without Eve or Noise
# ─────────────────────────────────────────────
def test_qber_no_eve_no_noise():
    """
    Verify that QBER is exactly 0.0 in an ideal channel with no
    eavesdropper and no noise, for both 2-basis and 3-basis modes.
    """
    print("=" * 60)
    print("TEST 4: QBER = 0 (No Eve, No Noise)")
    print("=" * 60)

    set_seed(42)
    n = 500
    backend = LocalBackend(noise_p=0.0)

    for k_bases in (2, 3):
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=k_bases)
        bob_bases = generate_bases(n, k=k_bases)

        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=None
        )

        a_sifted, b_sifted = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
        err = qber(a_sifted, b_sifted)
        status = "✓ PASS" if err == 0.0 else f"✗ FAIL (got {err:.4f})"
        print(f"k={k_bases}: QBER={err:.4f} (Expected 0.0) {status}")


# ─────────────────────────────────────────────
# TEST 5: QBER ~25% Under Full IR Attack (2-Basis)
# ─────────────────────────────────────────────
def test_qber_full_eve_2basis():
    """
    Verify that a full intercept-resend attack on 2-basis BB84
    produces QBER in the expected range of 0.20-0.30 (~25%).
    """
    print("=" * 60)
    print("TEST 5: QBER ~25% Under Full IR Attack (2-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 2000
    backend = LocalBackend(noise_p=0.0)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=2)
    bob_bases = generate_bases(n, k=2)
    eve = RandomInterceptResend(k_bases=2)

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_sifted, b_sifted = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
    err = qber(a_sifted, b_sifted)
    is_valid = 0.20 <= err <= 0.30
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.20-0.30) {status}")


# ─────────────────────────────────────────────
# TEST 6: QBER ~33% Under Full IR Attack (3-Basis)
# ─────────────────────────────────────────────
def test_qber_full_eve_3basis():
    """
    Verify that a full intercept-resend attack on 3-basis BB84
    produces QBER in the expected range of 0.27-0.38 (~33%).
    """
    print("=" * 60)
    print("TEST 6: QBER ~33% Under Full IR Attack (3-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 2000
    backend = LocalBackend(noise_p=0.0)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=3)
    bob_bases = generate_bases(n, k=3)
    eve = RandomInterceptResend(k_bases=3)

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_sifted, b_sifted = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
    err = qber(a_sifted, b_sifted)
    is_valid = 0.27 <= err <= 0.38
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.27-0.38) {status}")


# ─────────────────────────────────────────────
# TEST 7: Noise Model Increases QBER
# ─────────────────────────────────────────────
def test_noise_increases_qber():
    """
    Verify that increasing channel noise probability monotonically
    increases the observed QBER, with no eavesdropper present.
    """
    print("=" * 60)
    print("TEST 7: Noise Model Increases QBER Monotonically")
    print("=" * 60)

    set_seed(42)
    n = 2000
    noise_levels = [0.0, 0.05, 0.10, 0.15, 0.20]
    prev_qber = -1.0

    for noise_p in noise_levels:
        set_seed(42)
        backend = LocalBackend(noise_p=noise_p)
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=2)
        bob_bases = generate_bases(n, k=2)

        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=None
        )

        a_sifted, b_sifted = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
        err = qber(a_sifted, b_sifted)
        is_valid = err >= prev_qber
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"noise_p={noise_p:.2f}: QBER={err:.4f} {status}")
        prev_qber = err


# ─────────────────────────────────────────────
# TEST 8: Reproducibility (Seed-Based)
# ─────────────────────────────────────────────
def test_reproducibility():
    print("=" * 60)
    print("TEST 8: Reproducibility (Seed-Based)")
    print("=" * 60)

    n = 100
    results = []

    for run in range(3):
        set_seed(99)
        backend = LocalBackend(noise_p=0.05)
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=2)
        bob_bases = generate_bases(n, k=2)

        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=None
        )

        a_sifted, b_sifted = sift_keys(
            alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
        )
        err = qber(a_sifted, b_sifted)
        results.append(err)
        print(f"Run {run+1}: QBER={err:.4f}")

    all_equal = all(r == results[0] for r in results)
    status = "✓ PASS" if all_equal else "✗ FAIL"
    print(f"All runs identical: {all_equal} {status}")
    
# ─────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────
def run_all_tests():
    test_bit_generation()
    test_basis_generation()
    test_sifting_ratio()
    test_qber_no_eve_no_noise()
    test_qber_full_eve_2basis()
    test_qber_full_eve_3basis()
    test_noise_increases_qber()
    test_reproducibility()

    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()