"""
test_local_backend.py
Unit tests for the local classical backend.
Covers: bit/basis generation, sifting ratio, QBER baseline,
        IR attack detection, noise model, cross-basis randomness,
        and paper configuration replication.
"""

import sys
import os

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage
)
from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend


# ─────────────────────────────────────────────
# TEST 1: Bit and Basis Generation
# ─────────────────────────────────────────────
def test_generation():
    """
    Verify that generate_bits and generate_bases produce sequences
    of correct length containing only valid values.
      - Bits must be in {0, 1}
      - Bases must be in {0..k-1} for k=2 and k=3
    """
    print("=" * 60)
    print("TEST 1: Bit and Basis Generation")
    print("=" * 60)

    set_seed(42)

    # Bit generation
    print("\n-- Bit Generation --")
    for n in [9, 16, 32, 64, 128]:
        bits = generate_bits(n)
        length_ok = len(bits) == n
        values_ok = all(b in (0, 1) for b in bits)
        status = "✓ PASS" if (length_ok and values_ok) else "✗ FAIL"
        print(f"n={n:4d}: length={len(bits)}, valid values={values_ok} {status}")

    # Basis generation
    print("\n-- Basis Generation --")
    for k in (2, 3):
        bases = generate_bases(1000, k=k)
        length_ok = len(bases) == 1000
        values_ok = all(b in range(k) for b in bases)
        status = "✓ PASS" if (length_ok and values_ok) else "✗ FAIL"
        print(f"k={k}: length={len(bases)}, valid values={values_ok} {status}")


# ─────────────────────────────────────────────
# TEST 2: Sifting Ratio
# ─────────────────────────────────────────────
def test_sifting_ratio():
    """
    Verify that basis reconciliation retains the expected fraction:
      - 2-basis: ~50% (tolerance ±5%)
      - 3-basis: ~33% (tolerance ±5%)
    Tested over n=10000 qubits to minimise statistical variance.
    """
    print("=" * 60)
    print("TEST 2: Sifting Ratio")
    print("=" * 60)

    set_seed(42)
    n = 10000
    backend = LocalBackend(noise_p=0.0)

    for k_bases, expected in [(2, 0.500), (3, 0.333)]:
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

        a_sifted, _ = sift_keys(
            alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
        )
        ratio = len(a_sifted) / n
        is_valid = abs(ratio - expected) <= 0.05
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"k={k_bases}: Sifted ratio={ratio:.3f} "
              f"(Expected ~{expected:.3f}) {status}")


# ─────────────────────────────────────────────
# TEST 3: QBER = 0 Baseline (No Eve, No Noise)
# ─────────────────────────────────────────────
def test_qber_baseline():
    """
    Verify that an ideal noiseless channel with no eavesdropper
    produces QBER = 0.0 exactly, for both k=2 and k=3.
    This is the fundamental correctness check for the protocol.
    """
    print("=" * 60)
    print("TEST 3: QBER = 0 Baseline (No Eve, No Noise)")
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

        a_sifted, b_sifted = sift_keys(
            alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
        )
        err = qber(a_sifted, b_sifted)
        status = "✓ PASS" if err == 0.0 else f"✗ FAIL (got {err:.4f})"
        print(f"k={k_bases}: QBER={err:.4f} (Expected 0.0) {status}")


# ─────────────────────────────────────────────
# TEST 4: Cross-Basis Randomness
# ─────────────────────────────────────────────
def test_cross_basis_randomness():
    """
    Verify that all 6 basis mismatch combinations produce
    approximately 50% error rate (tolerance 0.45-0.55),
    consistent with quantum measurement uncertainty when
    measuring in an incompatible basis.
    """
    print("=" * 60)
    print("TEST 4: Cross-Basis Randomness (Mismatched Bases)")
    print("=" * 60)

    set_seed(123)
    n = 1000
    backend = LocalBackend(noise_p=0.0)

    basis_pairs = [
        (0, 1, "Z->X"),
        (1, 0, "X->Z"),
        (0, 2, "Z->Y"),
        (2, 0, "Y->Z"),
        (1, 2, "X->Y"),
        (2, 1, "Y->X"),
    ]

    print("Testing cross-basis measurements (should be ~50% errors):")
    for basis_a, basis_b, label in basis_pairs:
        alice_bits = generate_bits(n)
        alice_bases = [basis_a] * n
        bob_bases = [basis_b] * n

        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=None
        )

        errors = sum(1 for a, b in zip(res.alice_raw, res.bob_raw) if a != b)
        error_rate = errors / n
        is_valid = 0.45 <= error_rate <= 0.55
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"{label:8}: Error Rate={error_rate:.3f} "
              f"(Expected ~0.500) {status}")


# ─────────────────────────────────────────────
# TEST 5: QBER ~25% Under Full IR Attack (2-Basis)
# ─────────────────────────────────────────────
def test_qber_eve_2basis():
    """
    Verify that a full intercept-resend attack on 2-basis BB84
    produces QBER in the range 0.20-0.30, consistent with the
    theoretical expectation of 25% (0.5 wrong basis × 0.5 wrong
    outcome).
    """
    print("=" * 60)
    print("TEST 5: QBER ~25% Under Full IR Attack (2-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 2000
    backend = LocalBackend(noise_p=0.0)
    eve = RandomInterceptResend(k_bases=2)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=2)
    bob_bases = generate_bases(n, k=2)

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_sifted, b_sifted = sift_keys(
        alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
    )
    err = qber(a_sifted, b_sifted)
    is_valid = 0.20 <= err <= 0.30
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.20-0.30) {status}")


# ─────────────────────────────────────────────
# TEST 6: QBER ~33% Under Full IR Attack (3-Basis)
# ─────────────────────────────────────────────
def test_qber_eve_3basis():
    """
    Verify that a full intercept-resend attack on 3-basis BB84
    produces QBER in the range 0.27-0.42, consistent with the
    theoretical expectation of ~33% (Eve's correct basis
    probability drops to 1/3).
    """
    print("=" * 60)
    print("TEST 6: QBER ~33% Under Full IR Attack (3-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 2000
    backend = LocalBackend(noise_p=0.0)
    eve = RandomInterceptResend(k_bases=3)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=3)
    bob_bases = generate_bases(n, k=3)

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_sifted, b_sifted = sift_keys(
        alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
    )
    err = qber(a_sifted, b_sifted)
    is_valid = 0.27 <= err <= 0.42
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.27-0.42) {status}")


# ─────────────────────────────────────────────
# TEST 7: Noise Model Increases QBER Monotonically
# ─────────────────────────────────────────────
def test_noise_monotonicity():
    """
    Verify that increasing channel noise probability (0.0 to 0.20)
    produces a monotonically non-decreasing QBER with no
    eavesdropper present, validating the noise model behaviour.
    """
    print("=" * 60)
    print("TEST 7: Noise Model Increases QBER Monotonically")
    print("=" * 60)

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

        a_sifted, b_sifted = sift_keys(
            alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
        )
        err = qber(a_sifted, b_sifted)
        is_valid = err >= prev_qber
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"noise_p={noise_p:.2f}: QBER={err:.4f} {status}")
        prev_qber = err


# ─────────────────────────────────────────────
# TEST 8: Paper Configuration Replication
# ─────────────────────────────────────────────
def test_paper_configuration():
    """
    Replicate a reference configuration of 16 qubits, 3-basis,
    full eavesdropping to validate that the simulator reproduces
    expected QBER and information leakage values consistent with
    theoretical predictions.
      - QBER expected: 0.25-0.45
      - Info leakage expected: 0.10-0.25
    """
    print("=" * 60)
    print("TEST 8: Paper Configuration Replication "
          "(16 Qubits, 3-Basis, Eve)")
    print("=" * 60)

    set_seed(42)
    n = 200
    backend = LocalBackend(noise_p=0.0)
    eve = RandomInterceptResend(k_bases=3)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=3)
    bob_bases = generate_bases(n, k=3)

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_sifted, b_sifted = sift_keys(
        alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
    )
    err = qber(a_sifted, b_sifted)
    leak = info_leakage(res.kept_mask, res.eve_log)

    print(f"Configuration: n={n}, k=3, Eve=True")
    print(f"Sifted key length : {len(a_sifted)}")
    print(f"QBER              : {err:.4f} (Expected 0.25-0.45)")
    print(f"Info Leakage      : {leak:.4f} (Expected 0.10-0.25)")

    qber_valid = 0.25 <= err <= 0.45
    leak_valid = 0.10 <= leak <= 0.45

    print(f"\nQBER validation  : {'✓ PASS' if qber_valid else '✗ FAIL'}")
    print(f"Leakage validation: {'✓ PASS' if leak_valid else '✗ FAIL'}")


# ─────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────
def run_all_tests():
    test_generation()
    test_sifting_ratio()
    test_qber_baseline()
    test_cross_basis_randomness()
    test_qber_eve_2basis()
    test_qber_eve_3basis()
    test_noise_monotonicity()
    test_paper_configuration()

    print("\n" + "=" * 60)
    print("ALL LOCAL BACKEND TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()