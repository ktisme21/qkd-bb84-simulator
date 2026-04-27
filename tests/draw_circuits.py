from qiskit import QuantumCircuit
import matplotlib.pyplot as plt
import os

save_dir = "circuit_screenshots"
os.makedirs(save_dir, exist_ok=True)


# ── Circuit 1: 2-basis, no Eve ─────────────────────────────────────────────
# Shows Z basis (bit=0 → no gate, bit=1 → X gate)
# and X basis (bit=0 → H gate, bit=1 → X then H gate)

fig, axes = plt.subplots(1, 2, figsize=(10, 3))

# Z basis, bit=0
qc_z0 = QuantumCircuit(1, 1)
qc_z0.measure(0, 0)
qc_z0.draw('mpl', ax=axes[0], title="Z-basis, bit=0 → |0⟩")

# X basis, bit=0
qc_x0 = QuantumCircuit(1, 1)
qc_x0.h(0)
qc_x0.measure(0, 0)
qc_x0.draw('mpl', ax=axes[1], title="X-basis, bit=0 → |+⟩")

plt.suptitle("Circuit 1: 2-Basis Encoding (No Eve)", fontsize=13, fontweight='bold')
plt.tight_layout()
plt.savefig(f"{save_dir}/circuit1_2basis_no_eve.png", dpi=150, bbox_inches='tight')
plt.show()
print("Circuit 1 saved")


# ── Circuit 2: 3-basis, no Eve ─────────────────────────────────────────────
# Shows Y basis (bit=0 → H then S gate)

fig, axes = plt.subplots(1, 3, figsize=(14, 3))

# Z basis
qc_z = QuantumCircuit(1, 1)
qc_z.measure(0, 0)
qc_z.draw('mpl', ax=axes[0], title="Z-basis → |0⟩")

# X basis
qc_x = QuantumCircuit(1, 1)
qc_x.h(0)
qc_x.measure(0, 0)
qc_x.draw('mpl', ax=axes[1], title="X-basis → |+⟩")

# Y basis
qc_y = QuantumCircuit(1, 1)
qc_y.h(0)
qc_y.s(0)
qc_y.measure(0, 0)
qc_y.draw('mpl', ax=axes[2], title="Y-basis → |+i⟩")

plt.suptitle("Circuit 2: 3-Basis Encoding (No Eve)", fontsize=13, fontweight='bold')
plt.tight_layout()
plt.savefig(f"{save_dir}/circuit2_3basis_no_eve.png", dpi=150, bbox_inches='tight')
plt.show()
print("Circuit 2 saved")


# ── Circuit 3: 2-basis, with Eve ───────────────────────────────────────────
# Shows full Alice → Eve → Bob circuit with barriers separating sections

qc_eve2 = QuantumCircuit(1, 3)

# Alice encodes in X basis, bit=1
qc_eve2.x(0)
qc_eve2.h(0)
qc_eve2.barrier(label="Alice")

# Eve intercepts in Z basis (wrong basis)
qc_eve2.measure(0, 0)
qc_eve2.reset(0)
qc_eve2.barrier(label="Eve")

# Bob measures in X basis
qc_eve2.h(0)
qc_eve2.measure(0, 1)
qc_eve2.barrier(label="Bob")

qc_eve2.draw('mpl',
             title="Circuit 3: 2-Basis with Eve (Alice X-basis → Eve Z-basis → Bob X-basis)",
             fold=40)
plt.tight_layout()
plt.savefig(f"{save_dir}/circuit3_2basis_with_eve.png", dpi=150, bbox_inches='tight')
plt.show()
print("Circuit 3 saved")


# ── Circuit 4: 3-basis, with Eve ───────────────────────────────────────────
# Shows Alice Y basis, Eve guesses Z basis (wrong), Bob measures Y basis

qc_eve3 = QuantumCircuit(1, 3)

# Alice encodes in Y basis, bit=0
qc_eve3.h(0)
qc_eve3.s(0)
qc_eve3.barrier(label="Alice")

# Eve intercepts in Z basis (wrong basis)
qc_eve3.measure(0, 0)
qc_eve3.reset(0)
qc_eve3.barrier(label="Eve")

# Bob measures in Y basis
qc_eve3.h(0)
qc_eve3.s(0)
qc_eve3.measure(0, 1)
qc_eve3.barrier(label="Bob")

qc_eve3.draw('mpl',
             title="Circuit 4: 3-Basis with Eve (Alice Y-basis → Eve Z-basis → Bob Y-basis)",
             fold=40)
plt.tight_layout()
plt.savefig(f"{save_dir}/circuit4_3basis_with_eve.png", dpi=150, bbox_inches='tight')
plt.show()
print("Circuit 4 saved")

print(f"\nAll circuits saved to: {save_dir}/")