"""Minimal state-vector emulator; this is classical simulation, not QPU execution."""
import math

class Circuit:
    def __init__(self, num_qubits, name="circuit"):
        if isinstance(num_qubits, bool) or not isinstance(num_qubits, int) or num_qubits < 1:
            raise ValueError("num_qubits must be a positive integer")
        self.num_qubits, self.name, self.operations = num_qubits, name, []

    def ry(self, qubit, angle):
        self._check(qubit)
        if not math.isfinite(float(angle)):
            raise ValueError("angle must be finite")
        self.operations.append(("ry", qubit, float(angle)))

    def cx(self, control, target):
        self._check(control); self._check(target)
        if control == target:
            raise ValueError("control and target must differ")
        self.operations.append(("cx", control, target))

    def _check(self, q):
        if isinstance(q, bool) or not isinstance(q, int) or not 0 <= q < self.num_qubits:
            raise ValueError("qubit index out of range")

def simulate_statevector(circuit):
    if not isinstance(circuit, Circuit):
        raise TypeError("circuit must be Circuit")
    state = [0j] * (1 << circuit.num_qubits)
    state[0] = 1 + 0j
    for op in circuit.operations:
        if op[0] == "ry":
            _, q, angle = op
            c, s, mask = math.cos(angle / 2), math.sin(angle / 2), 1 << q
            for i in range(len(state)):
                if not i & mask:
                    j, a, b = i | mask, state[i], state[i | mask]
                    state[i], state[j] = c*a - s*b, s*a + c*b
        elif op[0] == "cx":
            _, control, target = op
            cm, tm = 1 << control, 1 << target
            for i in range(len(state)):
                if i & cm and not i & tm:
                    j = i | tm
                    state[i], state[j] = state[j], state[i]
        else:
            raise ValueError("unsupported gate: " + str(op[0]))
    return state
