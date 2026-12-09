import math
import unittest
from quantum_bridge.core import Circuit, simulate_statevector
from quantum_bridge.hybrid import ReuploadingQuantumHybrid, _expectation_z

class QuantumBridgeTests(unittest.TestCase):
    def test_ry_and_expectation(self):
        c=Circuit(1); c.ry(0,math.pi/2); state=simulate_statevector(c)
        self.assertAlmostEqual(abs(state[0])**2,.5,places=10)
        self.assertAlmostEqual(_expectation_z(state,1)[0],0.0,places=10)
    def test_cx(self):
        c=Circuit(2); c.ry(0,math.pi); c.cx(0,1)
        self.assertAlmostEqual(abs(simulate_statevector(c)[3])**2,1.0,places=10)
    def test_shots_reproducible(self):
        a=ReuploadingQuantumHybrid(2,shots=500,seed=9)
        b=ReuploadingQuantumHybrid(2,shots=500,seed=9)
        self.assertEqual(a._features([.2,-.3]),b._features([.2,-.3]))
    def test_optimizers(self):
        x=[[-1,-1],[-1,1],[1,-1],[1,1]]; y=[0,1,1,0]
        for opt in ("spsa","parameter-shift"):
            m=ReuploadingQuantumHybrid(2,depth=1,seed=5)
            h=m.fit(x,y,epochs=2,optimizer=opt,learning_rate=.02)
            self.assertEqual(len(h),2); self.assertTrue(all(math.isfinite(v) for v in h))
    def test_rejects_bad_labels(self):
        with self.assertRaises(ValueError):
            ReuploadingQuantumHybrid(2).fit([[0,0]],[3],epochs=1)

if __name__=="__main__": unittest.main()
