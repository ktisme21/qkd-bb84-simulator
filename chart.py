import matplotlib.pyplot as plt
import numpy as np

ns = [9, 12, 16, 32, 64, 128]

# ── Figure 6.1 — QBER vs qubit count ──────────────────────────────────────
fig1, ax1 = plt.subplots(figsize=(10, 6))
qber_2 = [0.253, 0.244, 0.247, 0.250, 0.252, 0.249]
qber_3 = [0.347, 0.340, 0.331, 0.336, 0.333, 0.329]
ain_n  = [9, 12, 16]
ain_q  = [0.77, 0.66, 0.81]

ax1.plot(ns, qber_2, 'o-', color='#1D9E75', linewidth=2, label='This study — 2-basis')
ax1.plot(ns, qber_3, 's-', color='#7F77DD', linewidth=2, label='This study — 3-basis')
ax1.scatter(ain_n, ain_q, marker='D', color='#D85A30', s=80, zorder=5, label='Ain et al. (2025)')
ax1.axhline(0.25,  color='#1D9E75', linestyle='--', linewidth=1, alpha=0.6, label='Theory 2-basis (0.25)')
ax1.axhline(0.333, color='#7F77DD', linestyle='--', linewidth=1, alpha=0.6, label='Theory 3-basis (0.33)')
ax1.set_xlabel('Qubit count (n)', fontsize=12)
ax1.set_ylabel('Average QBER', fontsize=12)
ax1.set_title('Figure 6.1 — QBER vs qubit count (with Eve)', fontsize=13, fontweight='bold')
ax1.legend(fontsize=10)
ax1.set_ylim(0, 1.0)
ax1.set_xticks(ns)
ax1.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('figure_6_1_qber.png', dpi=300, bbox_inches='tight')
plt.show()
print("Saved: figure_6_1_qber.png")

# ── Figure 6.2 — Pass Rate vs qubit count ─────────────────────────────────
fig2, ax2 = plt.subplots(figsize=(10, 6))
pr_2 = [43.2, 23, 24.8, 4.2, 2.2, 0.4]
pr_3 = [41, 30.4, 8.2, 2, 0.6, 0]

ax2.plot(ns, pr_2, 'o-', color='#1D9E75', linewidth=2, label='2-basis with Eve')
ax2.plot(ns, pr_3, 's-', color='#7F77DD', linewidth=2, label='3-basis with Eve')
ax2.set_xlabel('Qubit count (n)', fontsize=12)
ax2.set_ylabel('Pass rate (%)', fontsize=12)
ax2.set_title('Figure 6.2 — Detection pass rate vs qubit count (Eve enabled, noise=0%)',
              fontsize=13, fontweight='bold')
ax2.legend(fontsize=10)
ax2.set_ylim(0, 110)
ax2.set_xticks(ns)
ax2.grid(True, alpha=0.3)
ax2.annotate('Eve reliably detected\nat n≥64 for both configs',
             xy=(64, 2.2), xytext=(35, 40),
             fontsize=9, color='gray',
             arrowprops=dict(arrowstyle='->', color='gray', lw=1))
plt.tight_layout()
plt.savefig('figure_6_2_passrate.png', dpi=300, bbox_inches='tight')
plt.show()
print("Saved: figure_6_2_passrate.png")

# ── Figure 6.3 — Information Leakage comparison ───────────────────────────
fig3, ax3 = plt.subplots(figsize=(10, 6))
labels = ['2-basis\n(this study)', '2-basis\n(theory)', '3-basis\n(this study)', '3-basis\n(theory)']
values = [0.501, 0.500, 0.330, 0.333]
colors = ['#1D9E75', '#9FE1CB', '#7F77DD', '#CECBF6']
bars = ax3.bar(labels, values, color=colors, width=0.5, edgecolor='white')
for bar, val in zip(bars, values):
    ax3.text(bar.get_x() + bar.get_width() / 2,
             bar.get_height() + 0.01,
             f'{val:.3f}', ha='center', va='bottom',
             fontsize=11, fontweight='bold')
ax3.set_ylabel('Average information leakage', fontsize=12)
ax3.set_title('Figure 6.3 — Information leakage: 2-basis vs 3-basis (n=32, with Eve)',
              fontsize=13, fontweight='bold')
ax3.set_ylim(0, 0.7)
ax3.grid(True, alpha=0.3, axis='y')
plt.tight_layout()
plt.savefig('figure_6_3_leakage.png', dpi=300, bbox_inches='tight')
plt.show()
print("Saved: figure_6_3_leakage.png")

# ── Figure 6.4 — Noise impact on pass rate ────────────────────────────────
fig4, ax4 = plt.subplots(figsize=(10, 6))
pr_no_eve_0 = [100, 100, 100, 100, 100, 100]
pr_no_eve_5 = [86, 76.6, 90.2, 79.6, 92.4, 98.2]
pr_eve_0    = [43.2, 23, 24.8, 4.2, 2.2, 0.4]
pr_eve_5    = [35, 19.8, 16.6, 2.8, 0.6, 0.2]

ax4.plot(ns, pr_no_eve_0, 'o-', color='#1D9E75', linewidth=2, label='No Eve, noise=0%')
ax4.plot(ns, pr_no_eve_5, '^-', color='#85B7EB', linewidth=2, label='No Eve, noise=5%')
ax4.plot(ns, pr_eve_0,    's-', color='#D85A30', linewidth=2, label='With Eve, noise=0%')
ax4.plot(ns, pr_eve_5,    'D-', color='#EF9F27', linewidth=2, label='With Eve, noise=5%')
ax4.set_xlabel('Qubit count (n)', fontsize=12)
ax4.set_ylabel('Pass rate (%)', fontsize=12)
ax4.set_title('Figure 6.4 — Noise impact on pass rate (2-basis)',
              fontsize=13, fontweight='bold')
ax4.legend(fontsize=10)
ax4.set_ylim(0, 115)
ax4.set_xticks(ns)
ax4.grid(True, alpha=0.3)
plt.tight_layout()
plt.savefig('figure_6_4_noise.png', dpi=300, bbox_inches='tight')
plt.show()
print("Saved: figure_6_4_noise.png")