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

with st.sidebar:
    st.header("Parameters")
    n = st.select_slider("Total qubits (N)", options=[9, 12, 16, 32, 64, 96, 128], value=16)
    k_bases = st.radio("Bases (k)", options=[2, 3], index=0, help="2→ Z/X; 3→ Z/X/Y (simulated)")
    with_eve = st.checkbox("Enable Eve (intercept-resend)", value=False)
    noise_p = st.slider("Channel noise p (flip prob)", 0.0, 0.2, 0.00, 0.01)
    seed: Optional[int] = st.number_input("Seed (optional, blank = random)", value=42, step=1)
    run_btn = st.button("Run BB84")

st.write("This uses a pure-Python local backend (no Qiskit).")

def run_once(n: int, bases: int, with_eve: bool, seed: Optional[int]):
    # seeding
    set_seed(seed)
    if seed is not None:
        random.seed(seed)

    # generate
    alice_bits  = generate_bits(n)
    alice_bases = generate_bases(n, k=bases)
    bob_bases   = generate_bases(n, k=bases)

    # backend + eve
    backend = LocalBackend(noise_p=noise_p)
    eve = RandomInterceptResend(k_bases=bases) if with_eve else None

    # bb84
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
        key_pa = privacy_amplify(a_s, method="truncate")  # keep half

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
    out = run_once(n, k_bases, with_eve, seed)

    col1, col2, col3 = st.columns(3)
    col1.metric("Sifted length", out["sifted_len"])
    col2.metric("QBER", f"{out['qber']:.3f}")
    col3.metric("Kept ratio", f"{out['kept_ratio']:.2f}")

    st.progress(min(1.0, out["kept_ratio"]))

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
