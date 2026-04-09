# core/batch_experiments.py
from typing import List, Dict, Any, Callable
import pandas as pd
from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify,
    apply_error_correction  # NEW IMPORT
)

def run_batch_experiment(
    n_qubits: List[int],
    k_bases: List[int],
    noise_levels: List[float],
    with_eve: List[bool],
    n_trials: int = 10,
    backend_factory: Callable = None,
    pa_method: str = "truncate",
    base_seed: int = 42,
    use_error_correction: bool = True  # NEW PARAMETER
) -> pd.DataFrame:
    """
    Run batch experiments across parameter combinations.
    
    Args:
        n_qubits: List of qubit counts to test
        k_bases: List of basis counts (2 or 3)
        noise_levels: List of noise probabilities
        with_eve: List of eve enabled/disabled scenarios
        n_trials: Number of trials per configuration
        backend_factory: Function that returns a backend instance
        pa_method: Privacy amplification method
        base_seed: Starting seed for reproducibility
        use_error_correction: Enable CASCADE error correction
    
    Returns:
        DataFrame with all results
    """
    results = []
    
    total_configs = len(n_qubits) * len(k_bases) * len(noise_levels) * len(with_eve) * n_trials
    current = 0
    
    for n in n_qubits:
        for k in k_bases:
            for noise in noise_levels:
                for eve_enabled in with_eve:
                    for trial in range(n_trials):
                        seed = base_seed + trial
                        set_seed(seed)
                        
                        # Generate protocol data
                        alice_bits = generate_bits(n)
                        alice_bases = generate_bases(n, k=k)
                        bob_bases = generate_bases(n, k=k)
                        
                        # Get backend
                        backend = backend_factory(noise_p=noise)
                        
                        # Eve setup
                        from core.eavesdropper import RandomInterceptResend
                        eve = RandomInterceptResend(k_bases=k) if eve_enabled else None
                        
                        # Run protocol
                        res = encode_and_measure(alice_bits, alice_bases, bob_bases, backend, eve)
                        a_s, b_s = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
                        
                        # Calculate initial QBER
                        err_before_ec = qber(a_s, b_s)
                        leak = info_leakage(res.kept_mask, res.eve_log)
                        
                        # ERROR CORRECTION - NEW SECTION
                        ec_leaked_bits = 0
                        if use_error_correction and len(a_s) > 0:
                            a_s_corrected, b_s_corrected, ec_leaked_bits = apply_error_correction(
                                a_s, b_s, err_before_ec, method="cascade"
                            )
                            # Calculate QBER after correction
                            err_after_ec = qber(a_s_corrected, b_s_corrected)
                            # Use corrected keys
                            a_s = a_s_corrected
                            b_s = b_s_corrected
                        else:
                            err_after_ec = err_before_ec
                        
                        # Privacy amplification (use post-EC QBER for decision)
                        key_pa = []
                        if len(a_s) > 0 and err_after_ec < 0.11:
                            key_pa = privacy_amplify(a_s, method=pa_method)
                        
                        # Record results
                        results.append({
                            'n_qubits': n,
                            'k_bases': k,
                            'noise_p': noise,
                            'eve': eve_enabled,
                            'trial': trial,
                            'seed': seed,
                            'kept_ratio': sum(res.kept_mask) / len(res.kept_mask) if res.kept_mask else 0,
                            'sifted_len': len(a_s),
                            'qber_before_ec': err_before_ec,  # NEW
                            'qber_after_ec': err_after_ec,    # NEW
                            'ec_leaked_bits': ec_leaked_bits,  # NEW
                            'info_leak': leak,
                            'pa_len': len(key_pa),
                            'security_passed': err_after_ec < 0.11  # Changed to use post-EC QBER
                        })
                        
                        current += 1
                        
                        # Progress feedback
                        if current % max(1, total_configs // 10) == 0:
                            print(f"Progress: {current}/{total_configs} experiments completed ({current/total_configs*100:.1f}%)")
    
    return pd.DataFrame(results)


def analyze_batch_results(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute statistics from batch experiment results."""
    
    if len(df) == 0:
        return {
            'mean_qber_no_eve': 0.0,
            'mean_qber_with_eve': 0.0,
            'mean_qber_before_ec_no_eve': 0.0,  # NEW
            'mean_qber_after_ec_no_eve': 0.0,   # NEW
            'mean_qber_before_ec_with_eve': 0.0,  # NEW
            'mean_qber_after_ec_with_eve': 0.0,   # NEW
            'mean_ec_leaked_bits': 0.0,  # NEW
            'security_pass_rate': 0.0,
            'avg_kept_ratio': 0.0,
            'avg_key_efficiency': 0.0,
        }
    
    df_no_eve = df[df['eve'] == False]
    df_with_eve = df[df['eve'] == True]
    
    # Calculate statistics
    stats = {
        # Legacy metrics (for backward compatibility)
        'mean_qber_no_eve': df_no_eve['qber_after_ec'].mean() if len(df_no_eve) > 0 else 0.0,
        'mean_qber_with_eve': df_with_eve['qber_after_ec'].mean() if len(df_with_eve) > 0 else 0.0,
        
        # NEW: Detailed EC metrics
        'mean_qber_before_ec_no_eve': df_no_eve['qber_before_ec'].mean() if len(df_no_eve) > 0 else 0.0,
        'mean_qber_after_ec_no_eve': df_no_eve['qber_after_ec'].mean() if len(df_no_eve) > 0 else 0.0,
        'mean_qber_before_ec_with_eve': df_with_eve['qber_before_ec'].mean() if len(df_with_eve) > 0 else 0.0,
        'mean_qber_after_ec_with_eve': df_with_eve['qber_after_ec'].mean() if len(df_with_eve) > 0 else 0.0,
        'mean_ec_leaked_bits': df['ec_leaked_bits'].mean(),
        'ec_correction_rate': ((df['qber_before_ec'] - df['qber_after_ec']).mean() / df['qber_before_ec'].mean() * 100) if df['qber_before_ec'].mean() > 0 else 0.0,
        
        # Existing metrics
        'security_pass_rate': (df['security_passed'].sum() / len(df)) * 100,
        'avg_kept_ratio': df['kept_ratio'].mean(),
        'avg_key_efficiency': (df['pa_len'] / df['n_qubits']).mean(),
    }
    
    return stats