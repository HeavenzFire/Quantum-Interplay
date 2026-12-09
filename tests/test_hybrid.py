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
    def test_input_scale_parameter_shift_chain_rule(self):
        model=ReuploadingQuantumHybrid(2,depth=1,seed=12)
        x=[0.37,-0.22]
        base=model._params()
        # Input scales occupy the first depth*num_features entries.
        index=0; q=0; encoded_shift=math.pi/(2*x[q])
        plus=list(base); minus=list(base)
        plus[index]+=encoded_shift; minus[index]-=encoded_shift
        model._set_params(plus); fp=model._features(x)
        model._set_params(minus); fm=model._features(x)
        shifted=[x[q]*(a-b)*0.5 for a,b in zip(fp,fm)]
        eps=1e-6
        p=list(base); m=list(base); p[index]+=eps; m[index]-=eps
        model._set_params(p); f_plus=model._features(x)
        model._set_params(m); f_minus=model._features(x)
        numeric=[(a-b)/(2*eps) for a,b in zip(f_plus,f_minus)]
        model._set_params(base)
        for actual,expected in zip(shifted,numeric):
            self.assertAlmostEqual(actual,expected,places=5)
    def test_rejects_bad_labels(self):
        with self.assertRaises(ValueError):
            ReuploadingQuantumHybrid(2).fit([[0,0]],[3],epochs=1)

if __name__=="__main__": unittest.main()
