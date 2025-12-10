# core/batch_experiments.py
from typing import List, Dict, Any, Callable
import pandas as pd
from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify
)

def run_batch_experiment(
    n_qubits: List[int],
    k_bases: List[int],  # ← Fixed: was missing this parameter
    noise_levels: List[float],
    with_eve: List[bool],
    n_trials: int = 10,
    backend_factory: Callable = None,
    pa_method: str = "truncate"
) -> pd.DataFrame:
    """
    Run batch experiments across parameter combinations.
    
    Args:
        n_qubits: List of qubit counts to test
        k_bases: List of basis counts (2 or 3)  # ← Added this
        noise_levels: List of noise probabilities
        with_eve: List of eve enabled/disabled scenarios
        n_trials: Number of trials per configuration
        backend_factory: Function that returns a backend instance
        pa_method: Privacy amplification method
    
    Returns:
        DataFrame with all results
    """
    results = []
    
    total_configs = len(n_qubits) * len(k_bases) * len(noise_levels) * len(with_eve) * n_trials
    current = 0
    
    for n in n_qubits:
        for k in k_bases:  # ← Now using the parameter
            for noise in noise_levels:
                for eve_enabled in with_eve:
                    for trial in range(n_trials):
                        current += 1
                        
                        # Set unique seed for each trial
                        seed = hash((n, k, noise, eve_enabled, trial)) % (2**31)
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
                        
                        err = qber(a_s, b_s)
                        leak = info_leakage(res.kept_mask, res.eve_log)
                        
                        key_pa = []
                        if len(a_s) > 0 and err < 0.11:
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
                            'qber': err,
                            'info_leak': leak,
                            'pa_len': len(key_pa),
                            'security_passed': err < 0.11
                        })
                        
                        # Progress feedback (optional)
                        if current % 10 == 0:
                            print(f"Progress: {current}/{total_configs} experiments completed")
    
    return pd.DataFrame(results)


def analyze_batch_results(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute statistics from batch experiment results."""
    
    if len(df) == 0:
        return {
            'mean_qber_no_eve': 0.0,
            'mean_qber_with_eve': 0.0,
            'security_pass_rate': 0.0,
            'avg_kept_ratio': 0.0,
            'avg_key_efficiency': 0.0,
        }
    
    df_no_eve = df[df['eve'] == False]
    df_with_eve = df[df['eve'] == True]
    
    stats = {
        'mean_qber_no_eve': df_no_eve['qber'].mean() if len(df_no_eve) > 0 else 0.0,
        'mean_qber_with_eve': df_with_eve['qber'].mean() if len(df_with_eve) > 0 else 0.0,
        'security_pass_rate': (df['security_passed'].sum() / len(df)) * 100,
        'avg_kept_ratio': df['kept_ratio'].mean(),
        'avg_key_efficiency': (df['pa_len'] / df['n_qubits']).mean(),
    }
    
    return stats