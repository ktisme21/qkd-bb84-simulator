# core/backends/qiskit_backend.py
from __future__ import annotations
from typing import Any
import random

# Qiskit (AerSimulator is in qiskit-aer)
try:
    from qiskit import QuantumCircuit
    from qiskit_aer import AerSimulator
except Exception as e:
    # We’ll raise later in __init__ with a clearer message
    QuantumCircuit = None
    AerSimulator = None
    _import_error = e
else:
    _import_error = None


class QiskitBackend:
    """
    BB84 backend using Qiskit AerSimulator.
    - prepare(): returns a simple (bit, basis) carrier (we build circuit in measure()).
    - measure(): builds a 1-qubit circuit to prepare, optionally rotate, then measure.

    Basis mapping:
      0 = Z (computational)   |0>,|1>
      1 = X (Hadamard)        H|0>, H|1>
      2 = Y (phase + Hadamard) S.H |0>, S.H |1>  (only if you run k=3)

    Notes:
      - We do 1 shot per qubit (true BB84).
      - Optional classical noise can be faked by flipping the bit after sim, if you want.
    """
    def __init__(self, noise_p: float = 0.0, allow_y_basis: bool = True):
        if _import_error is not None or QuantumCircuit is None or AerSimulator is None:
            raise RuntimeError(
                "Qiskit backend requires 'qiskit' and 'qiskit-aer'. "
                "Install with: pip install qiskit qiskit-aer\n"
                f"Original import error: {_import_error}"
            )
        self.sim = AerSimulator()
        self.noise_p = max(0.0, min(1.0, noise_p))
        self.allow_y = allow_y_basis

    def prepare(self, bit: int, basis: int) -> Any:
        # We just carry the intended (bit, basis); actual circuit is built in measure()
        return (bit, basis)

    def _prep_in_basis(self, qc: QuantumCircuit, bit: int, basis: int):
        """
        Prepare |0> or |1> in the given basis.
        Strategy: prepare Z-basis state first, then rotate into requested basis.
        - Z basis: |0> (no gate) or |1> (X)
        - X basis: prepare |0>/<1> then H
        - Y basis: prepare then S^±1 H (we'll use S then H for (0->|+i>,1->|-i>) style)

        Prepare |0⟩ or |1⟩ in the given basis.
        
        Y-basis preparation:
        - For Y-basis, we apply H then S
        - This creates states |+i⟩ = H·S|0⟩ and |-i⟩ = H·S|1⟩
        - These are eigenstates of the Pauli-Y operator
        """
        # prepare |bit> in Z
        if bit == 1:
            qc.x(0)

        if basis == 0:  # Z
            return
        elif basis == 1:  # X = H basis
            qc.h(0)
        elif basis == 2:  # Y ~ S.H  (one of the common conventions)
            qc.h(0)
            qc.s(0)
        else:
            raise ValueError("Unsupported basis index")

    def _rotate_to_basis(self, qc: QuantumCircuit, basis: int):
        """
        Rotate measurement basis to Z so a Z-measure gives desired basis result.
        - To measure in X: apply H then measure in Z.
        - To measure in Y: apply S^† then H then measure in Z.
        """
        if basis == 0:      # Z: do nothing
            return
        elif basis == 1:    # X
            qc.h(0)
        elif basis == 2:    # Y
            qc.sdg(0)
            qc.h(0)
        else:
            raise ValueError(f"Unsupported basis index: {basis}")

    def measure(self, state: Any, basis: int) -> int:
        a_bit, a_basis = state

        qc = QuantumCircuit(1, 1)
        # Prepare Alice's state in her basis:
        self._prep_in_basis(qc, a_bit, a_basis)
        # (Eve is handled outside by caller; this backend only does clean channel sim)

        # Rotate to Bob's basis for measurement:
        self._rotate_to_basis(qc, basis)
        qc.measure(0, 0)

        # Run 1 shot:
        res = self.sim.run(qc, shots=1).result()
        counts = res.get_counts()
        # counts is like {'0': 1} or {'1': 1}
        bit = 1 if counts.get('1', 0) == 1 else 0

        # Optional classical flip to emulate extra noise:
        if self.noise_p > 0.0 and random.random() < self.noise_p:
            bit ^= 1
        return bit
