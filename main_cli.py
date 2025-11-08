# main_cli.py
import argparse
import random
from typing import Optional

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify
)
from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend


def run_once(n: int, bases: int, with_eve: bool, seed: Optional[int]):
    # Make runs reproducible (both internal RNG and Python's random)
    set_seed(seed)
    if seed is not None:
        random.seed(seed)

    alice_bits = generate_bits(n)
    alice_bases = generate_bases(n, k=bases)
    bob_bases = generate_bases(n, k=bases)

    backend = LocalBackend()
    eve = RandomInterceptResend(k_bases=bases) if with_eve else None

    res = encode_and_measure(
        bits=alice_bits,
        alice_bases=alice_bases,
        bob_bases=bob_bases,
        backend=backend,
        eve=eve
    )

    a_s, b_s = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
    err = qber(a_s, b_s)
    leak = info_leakage(res.kept_mask, res.eve_log)

    print("=== BB84 run ===")
    print(f"Total qubits           : {n}")
    print(f"Bases (k)              : {bases}")
    print(f"Eavesdropper           : {'ON' if with_eve else 'OFF'}")
    print(f"Sifted key length      : {len(a_s)}")
    print(f"QBER                   : {err:.3f}")
    print(f"Info leakage (est.)    : {leak:.3f}")

    # (Optional) Privacy amplification demo
    if len(a_s) > 0 and err < 0.11:  # toy threshold
        key_pa = privacy_amplify(a_s, method="truncate")  # keep half
        print(f"Post-PA key length     : {len(key_pa)}")
        print(f"Post-PA key (first 64) : {''.join(map(str, key_pa[:64]))}")
    else:
        print("Skipped privacy amplification (empty or high QBER).")


def main():
    p = argparse.ArgumentParser(description="BB84 CLI")
    p.add_argument("--n", type=int, default=16, help="number of qubits (e.g., 9/12/16)")
    p.add_argument("--bases", type=int, default=2, choices=[2, 3], help="number of bases")
    p.add_argument("--eve", type=int, default=0, help="1 to enable Eve")
    p.add_argument("--seed", type=int, default=42, help="random seed (int)")
    args = p.parse_args()

    run_once(n=args.n, bases=args.bases, with_eve=bool(args.eve), seed=args.seed)


if __name__ == "__main__":
    main()
