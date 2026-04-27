# gui/app.py
import streamlit as st
import random
from typing import Optional
import io
import pandas as pd
import os
import sys

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT_DIR not in sys.path:
    sys.path.insert(0, ROOT_DIR)

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify
)
from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend

st.set_page_config(page_title="BB84 Simulator", layout="wide")

page = st.sidebar.radio("🔬 Mode", ["Single Run", "Batch Experiments"], index=0)

if "seed_override" in st.session_state:
    seed_default = st.session_state["seed_override"]
else:
    seed_default = 42

st.sidebar.markdown(
    "<hr style='margin:4px 0;'/>",
    unsafe_allow_html=True
)
st.sidebar.markdown(
    "<h4 style='margin:4px 0;'>⚙️ Parameters</h4>",
    unsafe_allow_html=True
)

# Parameters that apply to both modes
pa_method = st.sidebar.selectbox("Privacy amplification", ["hash", "truncate"], index=0)

if page == "Single Run":
    st.title("🔐 BB84 Protocol – Single Run Simulator")
    
    # Single-run specific parameters
    with st.sidebar:
        st.subheader("Single Run Settings")
        n = st.select_slider("Total qubits (N)", options=[9, 12, 16, 32, 64, 96, 128], value=16)
        k_bases = st.radio("Bases (k)", options=[2, 3], index=0, help="2→ Z/X; 3→ Z/X/Y")
        with_eve = st.checkbox("Enable Eve (intercept-resend)", value=False)
        noise_p = st.slider("Channel noise p (flip prob)", 0.0, 0.2, 0.00, 0.01)
        seed = st.number_input("Seed (optional)", value=seed_default, step=1, key="seed_input")
        
        if st.sidebar.button("🎲 Randomize seed"):
            import time
            st.session_state["seed_override"] = int(time.time()) & 0x7FFFFFFF
            st.rerun()

        pa_target = st.number_input("PA target length (0 = auto)", value=0, min_value=0, step=1)
        backend_name = st.selectbox("Backend", ["Qiskit (Aer Simulator)", "Local (fast, pure Python)"], index=0)
        
        run_btn = st.button("▶️ Run BB84", type="primary", use_container_width=True)
    
    st.info("💡 Configure parameters in the sidebar and click **Run BB84**")
    
    def run_once(n: int, bases: int, with_eve: bool, seed: Optional[int], 
             backend_name: str, noise_p: float, pa_method: str, pa_target: int): 
        """Run single BB84 protocol execution."""
        # seeding
        set_seed(seed)
        if seed is not None:
            random.seed(seed)

        # generate
        alice_bits  = generate_bits(n)
        alice_bases = generate_bases(n, k=bases)
        bob_bases   = generate_bases(n, k=bases)

        # backend + eve
        if backend_name.startswith("Local"):
            backend = LocalBackend(noise_p=noise_p)
        else:
            try:
                from core.backends.qiskit_backend import QiskitBackend
                backend = QiskitBackend(noise_p=noise_p, allow_y_basis=(bases == 3))
            except Exception as e:
                st.error(f"Qiskit backend not available: {e}")
                st.stop()

        # Eve
        eve = RandomInterceptResend(k_bases=bases) if with_eve else None

        # run BB84
        res = encode_and_measure(
            bits=alice_bits,
            alice_bases=alice_bases,
            bob_bases=bob_bases,
            backend=backend,
            eve=eve
        )

        # sift + metrics
        a_s, b_s = sift_keys(alice_bases, bob_bases, (res.alice_raw, res.bob_raw))
        err = qber(a_s, b_s)
        leak = info_leakage(res.kept_mask, res.eve_log)

        # ERROR CORRECTION - always applied
        ec_leaked_bits = 0
        if len(a_s) > 0:
            from core.bb84_core import apply_error_correction
            a_s, b_s, ec_leaked_bits = apply_error_correction(
                a_s, b_s, err, method="cascade"
            )

        # privacy amplification (use err_after_ec instead of err for PA decision)
        key_pa = []
        if len(a_s) > 0 and err < 0.11:  # Changed from 'err' to 'err_after_ec'
            target = None if pa_target == 0 else int(pa_target)
            key_pa = privacy_amplify(a_s, target_len=target, method=pa_method)

        return {
            "alice_bits": alice_bits,
            "alice_bases": alice_bases,
            "bob_bases": bob_bases,
            "bob_raw": res.bob_raw,
            "sifted_len": len(a_s),
            "qber": err,
            "ec_leaked_bits": ec_leaked_bits,
            "leak": leak,
            "key_preview": "".join(map(str, a_s[:64])),
            "pa_len": len(key_pa),
            "pa_preview": "".join(map(str, key_pa[:64])),
            "kept_ratio": (sum(res.kept_mask) / len(res.kept_mask)) if res.kept_mask else 0.0,
            "eve_log": res.eve_log,
            "kept_mask": res.kept_mask,
            "key_bits_raw": a_s,
            "key_bits_pa": key_pa,
        }
    
    if run_btn:
        with st.spinner("🔄 Running BB84 protocol..."):
            out = run_once(n, k_bases, with_eve, seed, backend_name, noise_p, pa_method, pa_target)
        
        st.success("✅ Protocol execution completed!")

        # Main metrics
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("📊 Sifted Length", out["sifted_len"])
        col2.metric("⚠️ QBER", f"{out['qber']:.3f}")
        col3.metric("📈 Kept Ratio", f"{out['kept_ratio']:.2%}")
        col4.metric("🔓 Info Leakage", f"{out['leak']:.3f}")
        st.info(f"🔐 Error Correction leaked {out['ec_leaked_bits']} bits of information")
        
        # Progress bar
        st.progress(min(1.0, out["kept_ratio"]), text=f"Kept: {int(out['kept_ratio']*100)}%")
        
        # Tabs for organized display
        tab1, tab2, tab3, tab4 = st.tabs(["📊 Charts", "🔑 Keys", "📋 Details", "💾 Downloads"])
        
        with tab1:
            col_a, col_b = st.columns(2)
            
            with col_a:
                st.subheader("Kept vs Dropped")
                kept = int(out["kept_ratio"] * n)
                dropped = n - kept
                df_keep = pd.DataFrame({"count": [kept, dropped]}, index=["kept", "dropped"])
                st.bar_chart(df_keep)
            
            with col_b:
                st.subheader("Matches vs Mismatches")
                if out["sifted_len"] > 0:
                    mismatches = int(out["qber"] * out["sifted_len"])
                    matches = out["sifted_len"] - mismatches
                    df_err = pd.DataFrame({"count": [matches, mismatches]}, index=["matches", "mismatches"])
                    st.bar_chart(df_err)
            
            # Visualizations
            try:
                from core.visualizations import plot_basis_comparison, plot_key_generation_flow
                
                st.subheader("📊 Basis Comparison")
                display_n = min(32, n)
                fig_basis = plot_basis_comparison(
                    out['alice_bases'][:display_n],
                    out['bob_bases'][:display_n],
                    out['alice_bits'][:display_n],
                    out['bob_raw'][:display_n],
                    out['eve_log'][:display_n] if out['eve_log'] else None
                )
                st.pyplot(fig_basis)
                
                st.subheader("🔑 Key Generation Flow")
                fig_flow = plot_key_generation_flow(n, kept, out['sifted_len'], out['pa_len'])
                st.pyplot(fig_flow)
                
            except ImportError:
                st.warning("📦 Install matplotlib for visualizations: `pip install matplotlib`")
            except Exception as e:
                st.error(f"Visualization error: {e}")
        
        with tab2:
            qber_col = 'qber' if 'qber' in df.columns else 'qber_before_ec'

            # ── Baseline Table (no Eve, no noise) — FYP Table 6.1 ────────
            st.subheader("📋 Baseline Performance (no Eve, no noise)")
            st.caption("Averaged across all trials")

            baseline_df = summarize_baseline(df)
            if not baseline_df.empty:
                st.dataframe(baseline_df, use_container_width=True)
                baseline_csv = baseline_df.to_csv(index=False).encode()
                st.download_button(
                    "📄 Download Baseline Table (.csv)",
                    data=baseline_csv,
                    file_name="bb84_baseline_table.csv",
                    mime="text/csv"
                )
            else:
                st.warning("⚠️ No baseline data — run with noise=0.0 and Eve disabled to generate this table.")

            st.divider()

            # ── Full averaged results across all configurations ───────────
            st.subheader("📋 All Configurations — Averaged Results")
            st.caption("All parameter combinations averaged across trials")

            report_table = df.groupby(['n_qubits', 'k_bases', 'noise_p', 'eve']).agg(
                QBER         = (qber_col,     'mean'),
                Info_Leakage = ('info_leak',  'mean'),
                Sifted_Key   = ('sifted_len', 'mean'),
                PA_Key       = ('pa_len',     'mean'),
                Kept_Ratio   = ('kept_ratio', 'mean'),
                Pass_Rate    = ('security_passed', 'mean'),
                Trials       = ('trial',      'count')
            ).round(3).reset_index()

            report_table.columns = [
                'n', 'k', 'Noise', 'Eve',
                'QBER', 'Info Leakage', 'Avg Sifted Key',
                'Avg PA Key', 'Kept Ratio', 'Pass Rate', 'Trials'
            ]
            report_table['Eve'] = report_table['Eve'].map({True: 'Yes', False: 'No'})
            report_table['Pass Rate'] = (report_table['Pass Rate'] * 100).round(1).astype(str) + '%'
            st.dataframe(report_table, use_container_width=True)

            report_csv = report_table.to_csv(index=False).encode()
            st.download_button(
                "📄 Download Full Results Table (.csv)",
                data=report_csv,
                file_name="bb84_all_results.csv",
                mime="text/csv"
            )

            st.divider()

            # ── Raw data — always visible, no dropdown ────────────────────
            st.subheader("📋 Raw Trial Data")
            st.dataframe(df, use_container_width=True, height=400)
            st.subheader("📊 Summary Statistics")
            st.dataframe(df.describe(), use_container_width=True)
            
        with tab3:
            st.subheader("📊 Run Summary")
            summary = {
                "N": n,
                "Bases": k_bases,
                "Eve": with_eve,
                "Noise_p": noise_p,
                "Backend": backend_name,
                "Sifted_Length": out["sifted_len"],
                "Kept_Ratio": f"{out['kept_ratio']:.3f}",
                "QBER": f"{out['qber']:.3f}",
                "EC_Leaked_Bits": out["ec_leaked_bits"],
                "Info_Leakage": f"{out['leak']:.3f}",
                "PA_Length": out["pa_len"],
                "PA_Method": pa_method,
            }
            df = pd.DataFrame([summary]).T
            df.columns = ["Value"]
            st.dataframe(df, use_container_width=True)
            
            # Basis distribution for 3-basis mode
            if k_bases == 3:
                st.subheader("📊 Basis Distribution (3-Basis Mode)")
                from collections import Counter
                
                alice_basis_counts = Counter(out['alice_bases'])
                bob_basis_counts = Counter(out['bob_bases'])
                
                basis_names = {0: 'Z (0°/90°)', 1: 'X (45°/135°)', 2: 'Y (Phase)'}
                
                col1, col2 = st.columns(2)
                
                with col1:
                    st.write("**Alice's Basis Choice:**")
                    for basis_idx in range(3):
                        count = alice_basis_counts.get(basis_idx, 0)
                        pct = (count / n) * 100
                        st.write(f"{basis_names[basis_idx]}: {count} ({pct:.1f}%)")
                
                with col2:
                    st.write("**Bob's Basis Choice:**")
                    for basis_idx in range(3):
                        count = bob_basis_counts.get(basis_idx, 0)
                        pct = (count / n) * 100
                        st.write(f"{basis_names[basis_idx]}: {count} ({pct:.1f}%)")
        
        with tab4:
            st.subheader("💾 Download Results")
            
            # CSV summary
            summary_df = pd.DataFrame([{
                "N": n,
                "bases": k_bases,
                "eve": with_eve,
                "noise_p": noise_p,
                "sifted_len": out["sifted_len"],
                "kept_ratio": out["kept_ratio"],
                "qber": out["qber"],
                "info_leak": out["leak"],
                "pa_len": out["pa_len"],
            }])
            csv = summary_df.to_csv(index=False).encode()
            st.download_button(
                "📄 Download Run Summary (.csv)",
                data=csv,
                file_name="bb84_run_summary.csv",
                mime="text/csv"
            )
            
            # Raw sifted key
            if out["sifted_len"] > 0:
                raw_key_bytes = "".join(map(str, out["key_bits_raw"])).encode()
                st.download_button(
                    "🔑 Download Sifted Key (.txt)",
                    data=raw_key_bytes,
                    file_name="bb84_sifted_key.txt",
                    mime="text/plain"
                )
            
            # Post-PA key
            if out["pa_len"] > 0:
                pa_key_bytes = "".join(map(str, out["key_bits_pa"])).encode()
                st.download_button(
                    "🔒 Download Post-PA Key (.txt)",
                    data=pa_key_bytes,
                    file_name="bb84_post_pa.txt",
                    mime="text/plain"
                )

elif page == "Batch Experiments":
    st.title("🧪 BB84 Protocol – Batch Experiments")
    
    st.info("💡 Run multiple BB84 experiments with different parameter combinations to analyze trends")
    
    # Batch-specific parameters
    with st.sidebar:
        st.subheader("Batch Settings")
        batch_n = st.multiselect("Qubit counts", [9, 12, 16, 32, 64, 128], default=[16, 32])
        batch_bases = st.multiselect("Bases", [2, 3], default=[2, 3])
        batch_noise = st.multiselect("Noise levels", [0.0, 0.02, 0.05, 0.10], default=[0.0, 0.05])
        batch_eve = st.multiselect("Eve scenarios", ["No Eve", "With Eve"], default=["No Eve", "With Eve"])
        batch_trials = st.number_input("Trials per config", 1, 500, 5)
        
        # Add seed configuration
        st.subheader("Random Seed")
        base_seed = st.number_input("Base seed", min_value=0, max_value=10000, value=42,
                                   help="Starting seed value used for reproducibility")
        seed_mode = st.radio(
            "Seed mode",
            options=["incremental", "fixed"],
            index=0,
            help="Incremental: each trial uses base_seed + trial_number (more variance). Fixed: all trials use the same seed (tests robustness of single configuration)."
        )
        
        run_batch_btn = st.button("▶️ Run Batch Experiments", type="primary", use_container_width=True)
    
    if run_batch_btn:
        if not batch_n or not batch_bases or not batch_noise or not batch_eve:
            st.error("⚠️ Please select at least one option for each parameter")
            st.stop()

        try:
            from core.batch_experiments import run_batch_experiment, analyze_batch_results, summarize_baseline
        except ImportError as e:
            st.error(f"❌ Import error: {e}")
            st.stop()

        # Convert eve scenarios to boolean
        eve_list = [scenario == "With Eve" for scenario in batch_eve]
        
        with st.spinner("🔄 Running batch experiments... This may take a while."):
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            # Calculate total experiments
            total_experiments = len(batch_n) * len(batch_bases) * len(batch_noise) * len(eve_list) * batch_trials
            status_text.text(f"Running {total_experiments} experiments...")
            
            df = run_batch_experiment(
                n_qubits=batch_n,
                k_bases=batch_bases,
                noise_levels=batch_noise,
                with_eve=eve_list,
                n_trials=batch_trials,
                backend_factory=LocalBackend,
                pa_method=pa_method,
                base_seed = base_seed,
                use_error_correction=True,
                seed_mode=seed_mode
            )
            
            progress_bar.progress(100)
            status_text.text("")
        
        st.success(f"✅ Completed {len(df)} experiment runs!")
        if seed_mode == "fixed":
            st.info(f"🔢 Fixed seed: {base_seed} used for all {batch_trials} trials")
        else:
            st.info(f"🔢 Seeds used: {base_seed} to {base_seed + batch_trials - 1}")
        
        # Statistics
        stats = analyze_batch_results(df)
        
        st.subheader("📈 Overall Statistics")
        col1, col2, col3, col4 = st.columns(4)
        col1.metric("Mean QBER (no Eve)", f"{stats['mean_qber_no_eve']:.4f}")
        col2.metric("Mean QBER (with Eve)", f"{stats['mean_qber_with_eve']:.4f}")
        col3.metric("Security Pass Rate", f"{stats['security_pass_rate']:.1f}%")
        col4.metric("Avg Key Efficiency", f"{stats['avg_key_efficiency']:.2%}")
        
        # Tabs for organized display
        tab1, tab2, tab3 = st.tabs(["📊 Charts", "📋 Data Table", "💾 Downloads"])
        
        with tab1:
            try:
                from core.visualizations import plot_qber_vs_params
                
                st.subheader("📊 QBER Analysis")
                fig = plot_qber_vs_params(df.to_dict('records'))
                st.pyplot(fig)
            except ImportError:
                st.warning("📦 Install matplotlib for visualizations: `pip install matplotlib`")
            except Exception as e:
                st.error(f"Visualization error: {e}")
            
            # Additional charts
            st.subheader("📈 Results by Configuration")
            
            # Group by qubit count
            grouped = df.groupby('n_qubits').agg({
                'qber': 'mean',
                'kept_ratio': 'mean',
                'pa_len': 'mean'
            }).reset_index()
            
            col_a, col_b = st.columns(2)
            with col_a:
                st.write("**Mean QBER by Qubit Count**")
                st.bar_chart(grouped.set_index('n_qubits')['qber'])

            with col_b:
                st.write("**Mean PA Key Length by Qubit Count**")
                st.bar_chart(grouped.set_index('n_qubits')['pa_len'])
        
        with tab2:
            # ── FYP Report Table ─────────────────────────────────────────
            st.subheader("📋 Averaged Results by Configuration")
            st.caption("Averaged across all trials — use these values in your FYP report")

            qber_col = 'qber' if 'qber' in df.columns else 'qber_before_ec'

            report_table = df.groupby(['n_qubits', 'k_bases', 'noise_p', 'eve']).agg(
                QBER         = (qber_col,          'mean'),
                Info_Leakage = ('info_leak',        'mean'),
                Sifted_Key   = ('sifted_len',       'mean'),
                PA_Key       = ('pa_len',           'mean'),
                Kept_Ratio   = ('kept_ratio',       'mean'),
                Pass_Rate    = ('security_passed',  lambda x: round(x.mean() * 100, 1)),
                Trials       = ('trial',            'count')
            ).round(3).reset_index()

            report_table.columns = [
                'n', 'k', 'Noise', 'Eve',
                'QBER', 'Info Leakage', 'Avg Sifted Key',
                'Avg PA Key', 'Kept Ratio', 'Pass Rate (%)', 'Trials'
            ]
            report_table['Eve'] = report_table['Eve'].map({True: 'Yes', False: 'No'})
            st.dataframe(report_table, use_container_width=True)

            report_csv = report_table.to_csv(index=False).encode()
            st.download_button(
                "📄 Download FYP Report Table (.csv)",
                data=report_csv,
                file_name="bb84_fyp_report_table.csv",
                mime="text/csv"
            )

            # ── Baseline only (no Eve, no noise) ─────────────────────────
            baseline_df = summarize_baseline(df)
            if not baseline_df.empty:
                st.subheader("📋 Baseline Table (no Eve, no noise)")
                st.caption("Table 6.1 for your FYP report")
                st.dataframe(baseline_df, use_container_width=True)

                baseline_csv = baseline_df.to_csv(index=False).encode()
                st.download_button(
                    "📄 Download Baseline Table (.csv)",
                    data=baseline_csv,
                    file_name="bb84_baseline_table.csv",
                    mime="text/csv"
                )

            # ── Full raw data ─────────────────────────────────────────────
            with st.expander("🔍 View full raw data"):
                st.dataframe(df, use_container_width=True, height=400)
                st.dataframe(df.describe(), use_container_width=True)
        
        with tab3:
            st.subheader("💾 Download Results")
            
            csv = df.to_csv(index=False).encode()
            st.download_button(
                "📄 Download Batch Results (.csv)",
                data=csv,
                file_name="bb84_batch_results.csv",
                mime="text/csv",
                use_container_width=True
            )
            
            # Download summary statistics
            summary_csv = df.describe().to_csv().encode()
            st.download_button(
                "📊 Download Summary Statistics (.csv)",
                data=summary_csv,
                file_name="bb84_batch_summary.csv",
                mime="text/csv",
                use_container_width=True
            )