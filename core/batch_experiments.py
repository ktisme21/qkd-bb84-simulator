# core/batch_experiments.py
from typing import List, Dict, Any, Callable
import pandas as pd
from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify,
    apply_error_correction
)


def run_batch_experiment(
    n_qubits: List[int],
    k_bases: List[int],
    noise_levels: List[float],
    with_eve: List[bool],
    n_trials: int = 10,
    backend_factory: Callable = None,
    pa_method: str = "hash",
    base_seed: int = 42,
    use_error_correction: bool = True,
    seed_mode: str = "incremental",
) -> pd.DataFrame:

    if seed_mode not in ("incremental", "fixed"):
        raise ValueError("seed_mode must be 'incremental' or 'fixed'")

    results = []

    total_configs = len(n_qubits) * len(k_bases) * len(noise_levels) * len(with_eve) * n_trials
    current = 0

    for n in n_qubits:
        for k in k_bases:
            for noise in noise_levels:
                for eve_enabled in with_eve:
                    for trial in range(n_trials):
                        seed = base_seed if seed_mode == "fixed" else base_seed + trial
                        set_seed(seed)

                        # Generate protocol data
                        alice_bits  = generate_bits(n)
                        alice_bases = generate_bases(n, k=k)
                        bob_bases   = generate_bases(n, k=k)

                        # Backend
                        backend = backend_factory(noise_p=noise)

                        # Eve setup
                        from core.eavesdropper import RandomInterceptResend
                        eve = RandomInterceptResend(k_bases=k) if eve_enabled else None

                        # Run protocol
                        res = encode_and_measure(alice_bits, alice_bases, bob_bases, backend, eve)
                        a_s, b_s = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))

                        # QBER measured BEFORE error correction — this is the security indicator
                        err  = qber(a_s, b_s)
                        leak = info_leakage(res.kept_mask, res.eve_log)

                        # Error correction — runs silently, does NOT change the recorded QBER
                        ec_leaked_bits = 0
                        if use_error_correction and len(a_s) > 0:
                            a_s, b_s, ec_leaked_bits = apply_error_correction(
                                a_s, b_s, err, method="cascade"
                            )

                        # Privacy amplification — abort decision uses pre-EC QBER
                        key_pa = []
                        if len(a_s) > 0 and err < 0.11:
                            key_pa = privacy_amplify(a_s, method=pa_method)

                        results.append({
                            'n_qubits':       n,
                            'k_bases':        k,
                            'noise_p':        noise,
                            'eve':            eve_enabled,
                            'trial':          trial,
                            'seed':           seed,
                            'kept_ratio':     sum(res.kept_mask) / len(res.kept_mask) if res.kept_mask else 0,
                            'sifted_len':     len(a_s),
                            'qber':           err,
                            'ec_leaked_bits': ec_leaked_bits,
                            'info_leak':      leak,
                            'pa_len':         len(key_pa),
                            'security_passed': err < 0.11
                        })

                        current += 1
                        if current % max(1, total_configs // 10) == 0:
                            print(f"Progress: {current}/{total_configs} ({current/total_configs*100:.1f}%)")

    return pd.DataFrame(results)


def analyze_batch_results(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute summary statistics from batch results."""

    if len(df) == 0:
        return {
            'mean_qber_no_eve':    0.0,
            'mean_qber_with_eve':  0.0,
            'mean_ec_leaked_bits': 0.0,
            'security_pass_rate':  0.0,
            'avg_kept_ratio':      0.0,
            'avg_key_efficiency':  0.0,
        }

    df_no_eve   = df[df['eve'] == False]
    df_with_eve = df[df['eve'] == True]

    return {
        'mean_qber_no_eve':    df_no_eve['qber'].mean()   if len(df_no_eve)   > 0 else 0.0,
        'mean_qber_with_eve':  df_with_eve['qber'].mean() if len(df_with_eve) > 0 else 0.0,
        'mean_ec_leaked_bits': df['ec_leaked_bits'].mean(),
        'security_pass_rate':  (df['security_passed'].sum() / len(df)) * 100,
        'avg_kept_ratio':      df['kept_ratio'].mean(),
        'avg_key_efficiency':  (df['pa_len'] / df['n_qubits']).mean(),
    }


def summarize_baseline(df: pd.DataFrame) -> pd.DataFrame:
    """
    Return averaged baseline table (no Eve, no noise) for FYP report.
    Columns: n, k, QBER, Info Leakage, Avg Sifted Key, Avg PA Key, Kept Ratio, Trials
    """
    qber_col = 'qber' if 'qber' in df.columns else 'qber_before_ec'

    baseline = df[
        (df['eve'] == False) &
        (df['noise_p'] == 0.0)
    ].groupby(['n_qubits', 'k_bases']).agg(
        avg_qber       = (qber_col,    'mean'),
        avg_info_leak  = ('info_leak', 'mean'),
        avg_sifted_len = ('sifted_len','mean'),
        avg_pa_len     = ('pa_len',    'mean'),
        avg_kept_ratio = ('kept_ratio','mean'),
        trials         = ('trial',     'count')
    ).round(3).reset_index()

    baseline.columns = [
        'n', 'k', 'QBER', 'Info Leakage',
        'Avg Sifted Key', 'Avg PA Key', 'Kept Ratio', 'Trials'
    ]
    return baseline