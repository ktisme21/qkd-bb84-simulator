# core/backends/qiskit_backend.py
from qiskit import QuantumCircuit
from qiskit_aer import Aer  # <- modern import
from qiskit import transpile

# bases: 0=Z, 1=X, 2=Y
def _prep(circ, bit, basis):
    if bit == 1:
        circ.x(0)
    if basis == 1:      # X
        circ.h(0)
    elif basis == 2:    # Y
        circ.sdg(0); circ.h(0)

def _meas_in(circ, basis):
    if basis == 1:      # X
        circ.h(0)
    elif basis == 2:    # Y
        circ.h(0); circ.s(0)
    circ.measure(0, 0)

class QiskitBackend:
    def __init__(self, shots: int = 1, noise_model=None):
        self.backend = Aer.get_backend("aer_simulator")
        self.shots = shots
        self.noise_model = noise_model

    def prepare(self, bit: int, basis: int):
        return (bit, basis)

    def measure(self, state, basis: int) -> int:
        bit, a_basis = state
        qc = QuantumCircuit(1, 1)
        _prep(qc, bit, a_basis)
        _meas_in(qc, basis)
        qc = transpile(qc, self.backend)
        result = self.backend.run(qc, shots=self.shots, noise_model=self.noise_model).result()
        counts = result.get_counts()
        # return majority bit
        return 1 if counts.get('1', 0) >= counts.get('0', 0) else 0
