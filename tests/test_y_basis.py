import sys
import os

ROOT_DITR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DITR)

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber
)

from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend

def test_basis_matching_probabilities():
    """
    Test that basis matching works correctly for all 3 bases.
    When bases match, we should get deterministic results. (0 errors)
    When bases don't match, we should get approximately 50/50 results.
    """

    print("=" * 60)
    print("TEST 1: Basis Matching (No Eve, No Noise)")
    print("=" * 60)

    set_seed(42)
    n = 100
    backend = LocalBackend(noise_p=0.0)

    for k_bases in (2, 3):
        print(f"\n-- Testing with k={k_bases} bases --")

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

        a_sifted, b_sifted = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
        err = qber(a_sifted, b_sifted) 

        print(f"Total qubits: {n}")
        print(f"Sifted key length (Match bases): {len(a_sifted)}")
        print(f"QBER: {err:.4f}")
        print(f"✓ PASS" if err == 0.0 else f"✗ FAIL - Expected 0.0, got {err}")


def test_basis_mismatching_probabilities():
    """
    Test that basis mismatching works correctly for all 3 bases.
    When bases don't match, we should get approximately 50/50 results.
    """

    print("=" * 60)
    print("TEST 2: Basis Mismatching (No Eve, No Noise)")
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

    print("\nTesting cross-basis measurements (should be ~50% errors):")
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

        print(f"{label:8}: Error Rate = {error_rate:.3f} (Expected: ~0.500) {status}")


def test_y_basis_with_eve():
    """
    Test Y-basis specifically with eavesdropper present.
    With 3 bases, Eve has 1/3 chance of guessing correctly.
    """

    print("=" * 60)
    print("TEST 3: Y Basis with Eve (3 Bases)")
    print("=" * 60)

    set_seed(123)
    n = 500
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
    
    # Count how many Y-basis qubits were used
    y_basis_count = sum(1 for b in alice_bases if b == 2)
    y_basis_kept = sum(1 for i, b in enumerate(alice_bases) if b == 2 and res.kept_mask[i])
    
    print(f"\nTotal qubits: {n}")
    print(f"Y-basis qubits (Alice): {y_basis_count} ({y_basis_count/n*100:.1f}%)")
    print(f"Y-basis kept after sifting: {y_basis_kept}")
    print(f"Sifted key length: {len(a_sifted)}")
    print(f"QBER: {err:.4f}")
    
    # With Eve and 3 bases, expected QBER ~ 25%
    # (Eve guesses wrong 2/3 of time, introduces 50% errors on those)
    # 2/3 * 0.5 = 1/3 ≈ 0.33, but only on kept bits
    is_valid = 0.20 <= err <= 0.42
    status = "✓ PASS" if is_valid else "✗ FAIL"
    print(f"Expected QBER: 0.20-0.42 {status}")

def test_paper_configuration():
    """
    Replicate paper's 16qubits, 3-basis configuration
    Expected from TABLE 7: QBER ~0.35, Info Leakage ~0.15
    """
    print("=" * 60)
    print("TEST 4: Paper Configuration Replication (16 Qubits, 3 Bases, Eve)")
    print("=" * 60)

    set_seed(42)
    n = 16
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
    
    from core.bb84_core import info_leakage
    leak = info_leakage(res.kept_mask, res.eve_log)
    
    print(f"\nConfiguration: n={n}, k=3, Eve=True")
    print(f"Sifted key length: {len(a_sifted)}")
    print(f"QBER: {err:.4f} (Paper: ~0.35)")
    print(f"Info Leakage: {leak:.4f} (Paper: ~0.15)")
    
    # Check against paper's expected values (with some tolerance)
    qber_valid = 0.25 <= err <= 0.45
    leak_valid = 0.10 <= leak <= 0.25
    
    print(f"\nQBER validation: {'✓ PASS' if qber_valid else '✗ FAIL'}")
    print(f"Info leak validation: {'✓ PASS' if leak_valid else '✗ FAIL'}")


def run_all_tests():
    """Run all Y-basis validation tests."""
    test_basis_matching_probabilities()
    test_basis_mismatching_probabilities()
    test_y_basis_with_eve()
    test_paper_configuration()
    
    print("\n" + "=" * 60)
    print("ALL TESTS COMPLETED")
    print("=" * 60)


if __name__ == "__main__":
    run_all_tests()
