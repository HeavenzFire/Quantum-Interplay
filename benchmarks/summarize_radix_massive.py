"""Aggregate matrix artifacts with paired seed-wise comparisons."""
import json, math, statistics
from pathlib import Path

root=Path("all-results")
docs=[json.loads(p.read_text(encoding="utf-8")) for p in sorted(root.glob("radix_*.json"))]
rows=[r for d in docs for r in d["runs"]]
methods=sorted({r["method"] for r in rows})
workloads=sorted({r["workload"] for r in rows})
summary={}
for workload in workloads:
    summary[workload]={}
    for method in methods:
        group=[r for r in rows if r["workload"]==workload and r["method"]==method]
        if not group: continue
        summary[workload][method]={
          "n":len(group),
          "mean_test_accuracy":statistics.mean(r["test"]["accuracy"] for r in group),
          "mean_test_cross_entropy":statistics.mean(r["test"]["cross_entropy"] for r in group),
          "mean_test_brier":statistics.mean(r["test"]["brier"] for r in group),
          "mean_validation_accuracy":statistics.mean(r["validation"]["accuracy"] for r in group),
          "mean_train_seconds":statistics.mean(r["train_seconds"] for r in group),
          "total_circuits":sum(r["total_circuits"] for r in group),
          "total_shots":sum(r["total_shots"] for r in group)}
    for method in methods:
        control_method = "fourier_projection" if method=="vortex_projection" else "fourier_k12"
        if method==control_method: continue
        control={r["seed"]:r for r in rows if r["workload"]==workload and r["method"]==control_method}
        paired=[(r,control[r["seed"]]) for r in rows if r["workload"]==workload and r["method"]==method and r["seed"] in control]
        if not paired: continue
        deltas=[a["test"]["accuracy"]-b["test"]["accuracy"] for a,b in paired]
        summary[workload][method]["paired_accuracy_delta_vs_"+control_method]=statistics.mean(deltas)
        summary[workload][method]["paired_seed_wins_vs_"+control_method]=sum(d>0 for d in deltas)
        summary[workload][method]["paired_seed_ties_vs_"+control_method]=sum(d==0 for d in deltas)
        summary[workload][method]["paired_seed_losses_vs_"+control_method]=sum(d<0 for d in deltas)
payload={"run_count":len(rows),"method_count":len(methods),"workloads":workloads,
 "summary":summary,"runs":rows,
 "interpretation":"A method is not declared superior from one metric or one workload. Inspect paired seed results, calibration, and uncertainty; this study is classical emulation, not physical quantum hardware."}
Path("radix-massive-summary.json").write_text(json.dumps(payload,indent=2),encoding="utf-8")
print(json.dumps({k:{m:{x:v for x,v in s.items() if x!="n"} for m,s in val.items()} for k,val in summary.items()},indent=2))
