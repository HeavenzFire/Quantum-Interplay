import argparse,json,sys
from pathlib import Path
from dataclasses import asdict
from .engine import QCEError,run,doctor
def main():
 p=argparse.ArgumentParser(prog="qce",description="Quantum Container Engine — managed Linux sandbox"); sub=p.add_subparsers(dest="action",required=True)
 for name in ("doctor","status"):
  x=sub.add_parser(name); x.add_argument("--distro")
 r=sub.add_parser("run"); r.add_argument("--workspace",default="."); r.add_argument("--distro"); r.add_argument("--timeout",type=int,default=45); r.add_argument("--memory-mb",type=int,default=512); r.add_argument("--cpu-seconds",type=int,default=30); r.add_argument("command",nargs=argparse.REMAINDER)
 a=p.parse_args()
 if a.action in ("doctor","status"):
  result=asdict(doctor(a.distro)); print(json.dumps(result,indent=2)); sys.exit(0 if result["ready"] else 2)
 cmd=a.command[1:] if a.command and a.command[0]=="--" else a.command
 try:
  result=run(cmd,Path(a.workspace),a.distro,a.timeout,a.memory_mb,a.cpu_seconds); print(result["stdout"],end=""); print(result["stderr"],file=sys.stderr,end=""); sys.exit(result["returncode"])
 except (QCEError,OSError) as e: print(f"qce: {e}",file=sys.stderr); sys.exit(2)
if __name__=="__main__": main()
