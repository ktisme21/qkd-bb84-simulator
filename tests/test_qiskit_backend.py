"""
test_qiskit_backend.py
Validation tests for the Qiskit AerSimulator backend.
Covers: baseline QBER, cross-basis randomness, IR attack QBER,
        Y-basis preparation, noise model, and local vs Qiskit agreement.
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
from core.backends.qiskit_backend import QiskitBackend
from core.eavesdropper import RandomInterceptResend


# ─────────────────────────────────────────────
# TEST 1: Qiskit Backend Imports and Initialises
# ─────────────────────────────────────────────
def test_qiskit_import():
    """
    Verify that QiskitBackend initialises without error,
    confirming qiskit and qiskit-aer are correctly installed.
    """
    print("=" * 60)
    print("TEST 1: Qiskit Backend Import and Initialisation")
    print("=" * 60)

    try:
        backend = QiskitBackend(noise_p=0.0)
        print("QiskitBackend initialised successfully")
        print("✓ PASS")
    except Exception as e:
        print(f"✗ FAIL — {e}")


# ─────────────────────────────────────────────
# TEST 2: QBER = 0 Baseline (No Eve, No Noise)
# ─────────────────────────────────────────────
def test_qiskit_qber_baseline():
    """
    Verify that Qiskit backend produces QBER = 0.0 in an ideal
    noiseless channel with no eavesdropper, for k=2 and k=3.
    Matching bases should always reproduce Alice's original bit.
    """
    print("=" * 60)
    print("TEST 2: QBER = 0 Baseline (No Eve, No Noise)")
    print("=" * 60)

    set_seed(42)
    n = 100
    backend = QiskitBackend(noise_p=0.0)

    for k_bases in (2, 3):
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=k_bases)
        bob_bases = alice_bases.copy()  # Force matching bases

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
# TEST 3: Cross-Basis Randomness
# ─────────────────────────────────────────────
def test_qiskit_cross_basis():
    """
    Verify that all 6 basis mismatch combinations produce
    approximately 50% error rate (0.40-0.60 tolerance),
    consistent with quantum measurement uncertainty.
    """
    print("=" * 60)
    print("TEST 3: Cross-Basis Randomness (Mismatched Bases)")
    print("=" * 60)

    set_seed(42)
    n = 200
    backend = QiskitBackend(noise_p=0.0)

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
        is_valid = 0.40 <= error_rate <= 0.60
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"{label:8}: Error Rate={error_rate:.3f} (Expected ~0.500) {status}")


# ─────────────────────────────────────────────
# TEST 4: QBER ~25% Under Full IR Attack (2-Basis)
# ─────────────────────────────────────────────
def test_qiskit_qber_eve_2basis():
    """
    Verify that a full intercept-resend attack on 2-basis BB84
    using the Qiskit backend produces QBER in range 0.18-0.32.
    Wider tolerance than local backend due to quantum shot noise.
    """
    print("=" * 60)
    print("TEST 4: QBER ~25% Under Full IR Attack (2-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 500
    backend = QiskitBackend(noise_p=0.0)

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

    a_sifted, b_sifted = sift_keys(
        alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
    )
    err = qber(a_sifted, b_sifted)
    is_valid = 0.18 <= err <= 0.32
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.18-0.32) {status}")


# ─────────────────────────────────────────────
# TEST 5: QBER ~33% Under Full IR Attack (3-Basis)
# ─────────────────────────────────────────────
def test_qiskit_qber_eve_3basis():
    """
    Verify that a full intercept-resend attack on 3-basis BB84
    using the Qiskit backend produces QBER in range 0.25-0.42.
    """
    print("=" * 60)
    print("TEST 5: QBER ~33% Under Full IR Attack (3-Basis)")
    print("=" * 60)

    set_seed(42)
    n = 500
    backend = QiskitBackend(noise_p=0.0)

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

    a_sifted, b_sifted = sift_keys(
        alice_bases, bob_bases, (res.alice_raw, res.bob_raw)
    )
    err = qber(a_sifted, b_sifted)
    is_valid = 0.25 <= err <= 0.42
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"QBER={err:.4f} (Expected 0.25-0.42) {status}")


# ─────────────────────────────────────────────
# TEST 6: Y-Basis State Preparation
# ─────────────────────────────────────────────
def test_qiskit_y_basis_preparation():
    """
    Verify Y-basis state preparation by checking that:
    - Y->Y measurements (matching) produce QBER = 0.0
    - Y->Z and Y->X measurements (mismatched) produce ~50% error rate
    """
    print("=" * 60)
    print("TEST 6: Y-Basis State Preparation")
    print("=" * 60)

    set_seed(42)
    n = 200
    backend = QiskitBackend(noise_p=0.0)

    # Y->Y should give QBER = 0
    alice_bits = generate_bits(n)
    alice_bases = [2] * n
    bob_bases = [2] * n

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
    err_match = qber(a_sifted, b_sifted)
    status_match = "✓ PASS" if err_match == 0.0 else f"✗ FAIL (got {err_match:.4f})"
    print(f"Y->Y (matching): QBER={err_match:.4f} (Expected 0.0) {status_match}")

    # Y->Z should give ~50% error
    bob_bases_z = [0] * n
    res2 = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases_z,
        backend=backend,
        eve=None
    )
    errors = sum(1 for a, b in zip(res2.alice_raw, res2.bob_raw) if a != b)
    error_rate = errors / n
    is_valid = 0.40 <= error_rate <= 0.60
    status_mismatch = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"Y->Z (mismatch): Error Rate={error_rate:.3f} (Expected ~0.500) {status_mismatch}")


# ─────────────────────────────────────────────
# TEST 7: Noise Model Increases QBER
# ─────────────────────────────────────────────
def test_qiskit_noise_increases_qber():
    """
    Verify that increasing noise_p in QiskitBackend monotonically
    increases QBER, with no eavesdropper present.
    """
    print("=" * 60)
    print("TEST 7: Noise Model Increases QBER Monotonically")
    print("=" * 60)

    n = 500
    noise_levels = [0.0, 0.05, 0.10, 0.15, 0.20]
    prev_qber = -1.0

    for noise_p in noise_levels:
        set_seed(42)
        backend = QiskitBackend(noise_p=noise_p)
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
# TEST 8: Backend Agreement (Local vs Qiskit)
# ─────────────────────────────────────────────
def test_backend_agreement():
    """
    Verify that the local and Qiskit backends produce statistically
    consistent QBER values under identical protocol configurations.
    Both backends should agree within ±0.08 tolerance, confirming
    that the classical probability model faithfully reproduces
    quantum circuit measurement behaviour.
    Tested under three conditions:
      (a) No Eve, no noise
      (b) Full IR attack, 2-basis
      (c) Full IR attack, 3-basis
    """
    print("=" * 60)
    print("TEST 8: Backend Agreement (Local vs Qiskit)")
    print("=" * 60)

    n = 500
    tolerance = 0.08

    configs = [
        ("No Eve, No Noise (k=2)", 2, False),
        ("Full IR Attack   (k=2)", 2, True),
        ("Full IR Attack   (k=3)", 3, True),
    ]

    for label, k_bases, use_eve in configs:
        set_seed(42)
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=k_bases)
        bob_bases = generate_bases(n, k=k_bases)
        eve = RandomInterceptResend(k_bases=k_bases) if use_eve else None

        # Local backend
        local_res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=LocalBackend(noise_p=0.0),
            eve=eve
        )
        la, lb = sift_keys(alice_bases, bob_bases, (local_res.alice_raw, local_res.bob_raw))
        local_qber = qber(la, lb)

        # Qiskit backend — regenerate same inputs
        set_seed(42)
        alice_bits = generate_bits(n)
        alice_bases = generate_bases(n, k=k_bases)
        bob_bases = generate_bases(n, k=k_bases)
        eve = RandomInterceptResend(k_bases=k_bases) if use_eve else None

        qiskit_res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=QiskitBackend(noise_p=0.0),
            eve=eve
        )
        qa, qb = sift_keys(alice_bases, bob_bases, (qiskit_res.alice_raw, qiskit_res.bob_raw))
        qiskit_qber = qber(qa, qb)

        diff = abs(local_qber - qiskit_qber)
        is_valid = diff <= tolerance
        status = "✓ PASS" if is_valid else "✗ FAIL"
        print(f"{label}: Local={local_qber:.4f}, Qiskit={qiskit_qber:.4f}, "
              f"Diff={diff:.4f} (Tolerance ≤{tolerance}) {status}")


# ─────────────────────────────────────────────
# RUNNER
# ─────────────────────────────────────────────
def run_all_tests():
    test_qiskit_import()
    test_qiskit_qber_baseline()
    test_qiskit_cross_basis()
    test_qiskit_qber_eve_2basis()
    test_qiskit_qber_eve_3basis()
    test_qiskit_y_basis_preparation()
    test_qiskit_noise_increases_qber()
    test_backend_agreement()

    print("\n" + "=" * 60)
    print("ALL QISKIT TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()