"""Data-reuploading variational classifier with exact and finite-shot emulation."""
import bisect
import math
import random
from collections.abc import Sequence
from .core import Circuit, simulate_statevector

def _sigmoid(v):
    if v >= 0:
        z = math.exp(-min(v, 700.0)); return 1.0 / (1.0 + z)
    z = math.exp(max(v, -700.0)); return z / (1.0 + z)

def _expectation_z(state, qubits, shots=None, rng=None):
    probs = [abs(a)**2 for a in state]
    norm = sum(probs)
    if not math.isfinite(norm) or norm <= 0: raise ValueError("invalid state norm")
    probs = [p / norm for p in probs]
    if shots is None:
        return [sum(p * (1.0 if not ((i >> q) & 1) else -1.0) for i,p in enumerate(probs)) for q in range(qubits)]
    if isinstance(shots, bool) or not isinstance(shots, int) or shots < 1:
        raise ValueError("shots must be None or a positive integer")
    cumulative=[]; acc=0.0
    for p in probs: acc += p; cumulative.append(acc)
    cumulative[-1] = 1.0
    sampler = rng or random.Random()
    sums=[0]*qubits
    for _ in range(shots):
        basis=bisect.bisect_left(cumulative, sampler.random())
        for q in range(qubits): sums[q] += 1 if not ((basis >> q)&1) else -1
    return [v/shots for v in sums]

class ReuploadingQuantumHybrid:
    """Classical emulator of a data-reuploading variational quantum classifier."""
    def __init__(self, num_features, depth=2, shots=None, seed=144):
        for name,v in (("num_features",num_features),("depth",depth)):
            if isinstance(v,bool) or not isinstance(v,int) or v<1: raise ValueError(name+" must be positive integer")
        if shots is not None and (isinstance(shots,bool) or not isinstance(shots,int) or shots<1):
            raise ValueError("shots must be None or positive integer")
        if isinstance(seed,bool) or not isinstance(seed,int): raise ValueError("seed must be integer")
        self.num_features,self.depth,self.shots=num_features,depth,shots
        self._rng=random.Random(seed)
        self.input_scale=[[self._rng.uniform(.8,1.2) for _ in range(num_features)] for _ in range(depth)]
        self.theta=[[self._rng.uniform(-.2,.2) for _ in range(num_features)] for _ in range(depth)]
        self.readout_theta=[self._rng.uniform(-.2,.2) for _ in range(num_features)]
        self.weights=[self._rng.uniform(-.2,.2) for _ in range(num_features)]
        self.bias=0.0; self.training_steps=0

    def _inputs(self,x):
        if len(x)!=self.num_features: raise ValueError("wrong feature count")
        values=[float(v) for v in x]
        if not all(math.isfinite(v) for v in values): raise ValueError("features must be finite")
        return values

    def _features(self,x,theta=None,input_scale=None,readout_theta=None):
        x=self._inputs(x); theta=self.theta if theta is None else theta
        input_scale=self.input_scale if input_scale is None else input_scale
        readout_theta=self.readout_theta if readout_theta is None else readout_theta
        circuit=Circuit(self.num_features,"data-reuploading")
        for layer in range(self.depth):
            for q in range(self.num_features):
                circuit.ry(q,input_scale[layer][q]*x[q]+theta[layer][q])
            for q in range(self.num_features-1): circuit.cx(q,q+1)
        for q,a in enumerate(readout_theta): circuit.ry(q,a)
        return _expectation_z(simulate_statevector(circuit),self.num_features,self.shots,self._rng)

    def predict_proba(self,x):
        f=self._features(x)
        return _sigmoid(self.bias+sum(w*z for w,z in zip(self.weights,f)))

    def predict(self,x,threshold=.5):
        if not math.isfinite(threshold) or not 0<threshold<1: raise ValueError("threshold must be in (0,1)")
        return int(self.predict_proba(x)>=threshold)

    @staticmethod
    def _loss(p,y):
        p=min(max(p,1e-12),1-1e-12)
        return -(y*math.log(p)+(1-y)*math.log(1-p))

    def _dataset(self,samples,labels):
        if not samples or len(samples)!=len(labels): raise ValueError("samples and labels need equal nonzero lengths")
        ys=[float(y) for y in labels]
        if any(not math.isfinite(y) or y not in (0.0,1.0) for y in ys): raise ValueError("labels must be 0 or 1")
        for x in samples: self._inputs(x)
        return ys

    def loss(self,samples,labels):
        ys=self._dataset(samples,labels)
        return sum(self._loss(self.predict_proba(x),y) for x,y in zip(samples,ys))/len(ys)

    def _params(self):
        return [v for row in self.input_scale for v in row]+[v for row in self.theta for v in row]+list(self.readout_theta)

    def _set_params(self,p):
        expected=2*self.depth*self.num_features+self.num_features
        if len(p)!=expected or not all(math.isfinite(float(v)) for v in p): raise ValueError("invalid circuit parameters")
        k=0
        for matrix in (self.input_scale,self.theta):
            for row in matrix:
                for q in range(self.num_features): row[q]=float(p[k]); k+=1
        self.readout_theta=[float(v) for v in p[k:k+self.num_features]]

    def fit(self,samples,labels,*,epochs=120,learning_rate=.15,optimizer="spsa",spsa_a=.08,spsa_c=.1,spsa_alpha=.602,spsa_gamma=.101):
        ys=self._dataset(samples,labels)
        if isinstance(epochs,bool) or not isinstance(epochs,int) or epochs<1: raise ValueError("epochs must be positive integer")
        if not math.isfinite(learning_rate) or learning_rate<=0: raise ValueError("learning_rate must be positive")
        if optimizer not in ("spsa","parameter-shift"): raise ValueError("optimizer must be spsa or parameter-shift")
        n=len(samples); history=[]; shift=math.pi/2
        for epoch in range(epochs):
            oldw=list(self.weights); gw=[0.0]*self.num_features; gb=0.0
            for x,y in zip(samples,ys):
                f=self._features(x); p=_sigmoid(self.bias+sum(w*z for w,z in zip(oldw,f))); d=p-y
                gb+=d
                for q in range(self.num_features): gw[q]+=d*f[q]
            self.weights=[w-learning_rate*g/n for w,g in zip(self.weights,gw)]
            self.bias-=learning_rate*gb/n
            params=self._params()
            if optimizer=="spsa":
                delta=[self._rng.choice((-1.0,1.0)) for _ in params]
                ak=spsa_a/((epoch+1)**spsa_alpha); ck=spsa_c/((epoch+1)**spsa_gamma)
                self._set_params([p+ck*d for p,d in zip(params,delta)]); lp=self.loss(samples,labels)
                self._set_params([p-ck*d for p,d in zip(params,delta)]); lm=self.loss(samples,labels)
                grad=[(lp-lm)/(2*ck*d) for d in delta]
                self._set_params([p-ak*g for p,g in zip(params,grad)])
            else:
                grad=[0.0]*len(params)
                scale_count=self.depth*self.num_features
                theta_count=scale_count
                for x,y in zip(samples,ys):
                    f=self._features(x)
                    prob=_sigmoid(self.bias+sum(w*z for w,z in zip(self.weights,f)))
                    d=prob-y
                    for i in range(len(params)):
                        plus=list(params); minus=list(params); chain=1.0
                        if i < scale_count:
                            q=i % self.num_features
                            if x[q] == 0.0:
                                continue
                            # Shift the encoded gate angle by +/- pi/2, then apply d(angle)/d(scale)=x[q].
                            parameter_shift=shift/x[q]
                            chain=x[q]
                        else:
                            parameter_shift=shift
                        plus[i]+=parameter_shift; minus[i]-=parameter_shift
                        self._set_params(plus); fp=self._features(x)
                        self._set_params(minus); fm=self._features(x)
                        dz=[(a-b)*.5*chain for a,b in zip(fp,fm)]
                        grad[i]+=d*sum(w*z for w,z in zip(self.weights,dz))
                        self._set_params(params)
                self._set_params([p-learning_rate*g/n for p,g in zip(params,grad)])
            self.training_steps+=1
            history.append(self.loss(samples,labels))
        return history

    def to_dict(self):
        return {"model":"reuploading-quantum-classical-hybrid","model_version":"0.3.0",
                "num_features":self.num_features,"depth":self.depth,"shots":self.shots,
                "execution_kind":"FINITE_SHOT_EMULATION" if self.shots is not None else "EXACT_STATEVECTOR_EMULATION",
                "hardware_execution":False,"optimizer_support":["spsa","parameter-shift"],
                "input_scale":[list(r) for r in self.input_scale],"theta":[list(r) for r in self.theta],
                "readout_theta":list(self.readout_theta),"classical_weights":list(self.weights),
                "classical_bias":self.bias,"training_steps":self.training_steps}
