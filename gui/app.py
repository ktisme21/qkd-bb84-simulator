# gui/app.py
import streamlit as st
import random
from typing import Optional
import io
import pandas as pd  # (optional; safe to keep even if unused)

from core.bb84_core import (
    set_seed, generate_bits, generate_bases,
    encode_and_measure, sift_keys, qber, info_leakage, privacy_amplify
)
from core.backends.local_backend import LocalBackend
from core.eavesdropper import RandomInterceptResend

st.set_page_config(page_title="BB84 Simulator", layout="centered")
st.title("BB84 Protocol – Quick Simulator")

# If we randomized a seed earlier, use it as the default
if "seed_override" in st.session_state:
    seed_default = st.session_state["seed_override"]
else:
    seed_default = 42  # your normal default

with st.sidebar:
    st.header("Parameters")
    n = st.select_slider("Total qubits (N)", options=[9, 12, 16, 32, 64, 96, 128], value=16)
    k_bases = st.radio("Bases (k)", options=[2, 3], index=0, help="2→ Z/X; 3→ Z/X/Y (simulated)")
    with_eve = st.checkbox("Enable Eve (intercept-resend)", value=False)
    noise_p = st.slider("Channel noise p (flip prob)", 0.0, 0.2, 0.00, 0.01)
    seed = st.number_input("Seed (optional, blank = random)", value=seed_default, step=1, key="seed_input")
    pa_method = st.selectbox("Privacy amplification", ["truncate", "hash"], index=0)
    pa_target = st.number_input("PA target length (0 = auto)", value=0, min_value=0, step=1)
    backend_name = st.selectbox("Backend", ["Local (fast, pure Python)", "Qiskit (Aer Simulator)"], index=0)
    
    if st.button("Randomize seed"):
        import time
        st.session_state["seed_override"] = int(time.time()) & 0x7FFFFFFF
        st.rerun()  # <-- updated API

    run_btn = st.button("Run BB84")

st.write("This uses a pure-Python local backend (no Qiskit).")

# def run_once(n: int, bases: int, with_eve: bool, seed: Optional[int], pa_method: str, pa_target: int):
def run_once(n: int, bases: int, with_eve: bool, seed: Optional[int], backend_name: str):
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
        from core.backends.local_backend import LocalBackend
        backend = LocalBackend(noise_p=noise_p)
    else:
        try:
            from core.backends.qiskit_backend import QiskitBackend
            backend = QiskitBackend(noise_p=noise_p, allow_y_basis=(bases == 3))
        except Exception as e:
            import streamlit as st
            st.error(f"Qiskit backend not available: {e}")
            st.stop()

    # Eve (unchanged)
    eve = RandomInterceptResend(k_bases=bases) if with_eve else None

    # run BB84 as before...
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

    # simple PA (optional)
    key_pa = []
    if len(a_s) > 0 and err < 0.11:
        target = None if pa_target == 0 else int(pa_target)
        key_pa = privacy_amplify(a_s, target_len=target, method=pa_method)  # keep half


    return {
        "sifted_len": len(a_s),
        "qber": err,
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
    # out = run_once(n, k_bases, with_eve, seed, pa_method, pa_target)
    out = run_once(n, k_bases, with_eve, seed, backend_name)

    col1, col2, col3 = st.columns(3)
    col1.metric("Sifted length", out["sifted_len"])
    col2.metric("QBER", f"{out['qber']:.3f}")
    col3.metric("Kept ratio", f"{out['kept_ratio']:.2f}")

    st.progress(min(1.0, out["kept_ratio"]))

    # Kept vs dropped
    kept = int(out["kept_ratio"] * n)
    dropped = n - kept
    df_keep = pd.DataFrame({"count": [kept, dropped]}, index=["kept", "dropped"])
    st.subheader("Kept vs Dropped (basis match)")
    st.bar_chart(df_keep)

    # Sifted matches vs mismatches
    if out["sifted_len"] > 0:
        mismatches = int(out["qber"] * out["sifted_len"])
        matches = out["sifted_len"] - mismatches
        df_err = pd.DataFrame({"count": [matches, mismatches]}, index=["matches", "mismatches"])
        st.subheader("Sifted matches vs mismatches")
        st.bar_chart(df_err)

    st.subheader("Key (first 64 bits)")
    st.code(out["key_preview"] if out["key_preview"] else "(empty)", language="text")

    st.subheader("Info leakage (est.)")
    st.write(f"{out['leak']:.3f} (fraction of kept positions where Eve guessed basis)")

    st.subheader("Privacy amplification (toy)")
    if out["pa_len"] > 0:
        st.write(f"Post-PA length: {out['pa_len']}")
        st.code(out["pa_preview"], language="text")
    else:
        st.info("Skipped PA (empty sifted key or QBER too high).")

    st.caption(f"PA method: {pa_method} | target: {'auto' if pa_target==0 else pa_target}")

    summary = {
        "N": n,
        "bases": k_bases,
        "eve": with_eve,
        "noise_p": noise_p,
        "sifted_len": out["sifted_len"],
        "kept_ratio": out["kept_ratio"],
        "qber": out["qber"],
        "info_leak": out["leak"],
        "pa_len": out["pa_len"],
        "pa_method": pa_method,
        "pa_target": None if pa_target == 0 else int(pa_target),
    }
    df = pd.DataFrame([summary])
    st.subheader("Run summary")
    st.dataframe(df, use_container_width=True)
    csv = df.to_csv(index=False).encode()
    st.download_button("Download run summary (.csv)", data=csv, file_name="bb84_run_summary.csv", mime="text/csv")

    # ---- Download buttons (NOW it's safe; we have `out`) ----
    if out["sifted_len"] > 0:
        raw_key_bytes = "".join(map(str, out["key_bits_raw"])).encode()
        st.download_button(
            "Download sifted key (.txt)",
            data=raw_key_bytes,
            file_name="bb84_sifted_key.txt",
            mime="text/plain"
        )

    if out["pa_len"] > 0:
        pa_key_bytes = "".join(map(str, out["key_bits_pa"])).encode()
        st.download_button(
            "Download post-PA key (.txt)",
            data=pa_key_bytes,
            file_name="bb84_post_pa.txt",
            mime="text/plain"
        )
else:
    st.info("Set parameters in the sidebar and click **Run BB84**.")
