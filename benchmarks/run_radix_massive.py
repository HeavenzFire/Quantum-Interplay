"""Large, matched-width radix benchmark for GitHub Actions."""
from __future__ import annotations
import argparse, json, math, random, statistics, time, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from quantum_bridge.hybrid import ReuploadingQuantumHybrid
from quantum_bridge.optimizers import fit_spsa

BASES = (2, 3, 4, 5, 8, 10, 12, 16)
METHODS = tuple([f"radix_{b}" for b in BASES] + ["fourier_k12", "fourier_projection", "vortex_projection"])
WORKLOADS = ("xor", "rings", "moons")

def make_large_dataset(name: str, seed: int, n: int = 1000):
    rng = random.Random(seed)
    xs, ys = [], []
    if name == "xor":
        for _ in range(n):
            x, y = rng.uniform(-1, 1), rng.uniform(-1, 1)
            xs.append([x, y]); ys.append(int(x * y < 0))
    elif name == "rings":
        for i in range(n):
            label = i % 2
            angle = rng.random() * 2 * math.pi
            radius = (0.35 if label == 0 else 0.78) + rng.gauss(0, 0.055)
            xs.append([radius * math.cos(angle), radius * math.sin(angle)])
            ys.append(label)
    elif name == "moons":
        for i in range(n):
            label = i % 2
            angle = rng.random() * math.pi
            if label == 0: x, y = math.cos(angle), math.sin(angle)
            else: x, y = 1 - math.cos(angle), 0.5 - math.sin(angle)
            xs.append([x / 1.5 - 0.33, y / 1.5 - 0.33]); ys.append(label)
    else: raise ValueError("unknown workload")
    order = list(range(n)); rng.shuffle(order)
    xs = [xs[i] for i in order]; ys = [ys[i] for i in order]
    return (xs[:600], ys[:600], xs[600:800], ys[600:800], xs[800:], ys[800:])

def radix_encode(xs, base):
    out=[]
    for row in xs:
        encoded=[]
        for x in row:
            u=min(max((float(x)+1.0)/2.0,0.0),math.nextafter(1.0,0.0))
            for _ in range(2):
                u*=base; digit=int(u); u-=digit
                angle=2.0*math.pi*digit/base
                encoded.extend((math.sin(angle),math.cos(angle)))
        out.append(encoded)
    return out

def fourier_encode(xs):
    out=[]
    for row in xs:
        z=[]
        for x in row:
            phase=math.pi*(float(x)+1.0)
            for k in (1,2):
                z.extend((math.sin(k*phase),math.cos(k*phase)))
        out.append(z)
    return out

def pooled_harmonics_encode(xs, harmonics):
    out=[]
    for row in xs:
        z=[]
        for x in row:
            phase=math.pi*(float(x)%2.0)
            z.extend((sum(math.sin(k*phase) for k in harmonics)/math.sqrt(len(harmonics)),
                      sum(math.cos(k*phase) for k in harmonics)/math.sqrt(len(harmonics))))
        out.append(z)
    return out

def encode(xs, method):
    if method.startswith("radix_"): return radix_encode(xs,int(method.split("_")[1]))
    if method=="fourier_k12": return fourier_encode(xs)
    if method=="fourier_projection": return pooled_harmonics_encode(xs,(1,2,3))
    if method=="vortex_projection": return pooled_harmonics_encode(xs,(1,2,4))
    raise ValueError("unknown method")

def evaluate(model,xs,ys):
    probs=[model.predict_proba(x) for x in xs]
    loss=0.0; correct=0; brier=0.0
    for p,y in zip(probs,ys):
        p=min(max(p,1e-12),1-1e-12)
        loss-=y*math.log(p)+(1-y)*math.log(1-p)
        correct+=int((p>=.5)==bool(y)); brier+=(p-y)**2
    n=len(ys)
    return {"accuracy":correct/n,"cross_entropy":loss/n,"brier":brier/n}

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument("--method",required=True,choices=METHODS)
    ap.add_argument("--workload",required=True,choices=WORKLOADS)
    ap.add_argument("--seeds",type=int,nargs="+",default=list(range(100,130)))
    ap.add_argument("--epochs",type=int,default=30)
    ap.add_argument("--depth",type=int,default=2)
    ap.add_argument("--min-shots",type=int,default=64)
    ap.add_argument("--max-shots",type=int,default=256)
    ap.add_argument("--output",default=None)
    args=ap.parse_args()
    runs=[]
    for seed in args.seeds:
        tx,ty,vx,vy,qx,qy=make_large_dataset(args.workload,seed)
        xtr=encode(tx,args.method); xval=encode(vx,args.method); xtest=encode(qx,args.method)
        model=ReuploadingQuantumHybrid(len(xtr[0]),depth=args.depth,shots=args.max_shots,seed=seed)
        started=time.perf_counter()
        metrics=fit_spsa(model,xtr,ty,epochs=args.epochs,min_shots=args.min_shots,
            max_shots=args.max_shots,seed=seed,head_learning_rate=.1,head_momentum=.5)
        elapsed=time.perf_counter()-started
        model.shots=None
        row={"workload":args.workload,"method":args.method,"seed":seed,
             "train_size":len(ty),"validation_size":len(vy),"test_size":len(qy),
             "feature_width":len(xtr[0]),"epochs":args.epochs,"depth":args.depth,
             "train_seconds":elapsed,"total_circuits":metrics["total_circuits_run"],
             "total_shots":metrics["total_shots_fired"],
             "validation":evaluate(model,xval,vy),"test":evaluate(model,xtest,qy),
             "execution_kind":"classical_emulation","hardware_execution":False,
             "energy_measured":False}
        runs.append(row); print(json.dumps(row,sort_keys=True),flush=True)
    payload={"config":{"method":args.method,"workload":args.workload,"seeds":args.seeds,
        "epochs":args.epochs,"depth":args.depth,"shots":[args.min_shots,args.max_shots],
        "n_per_seed":1000,"split":[600,200,200],"radix_bases":BASES},
        "runs":runs,
        "note":"Large exploratory finite-shot classical-emulator study. No QPU, no physical energy measurement. Hyperparameters fixed in advance; test data never used for selection."}
    output=Path(args.output or f"artifacts/radix_{args.method}_{args.workload}.json")
    output.parent.mkdir(parents=True,exist_ok=True); output.write_text(json.dumps(payload,indent=2),encoding="utf-8")
    print("WROTE "+str(output),flush=True)

if __name__=="__main__": main()

# GitHub Actions trigger refresh: workflow is registered on the default branch.
