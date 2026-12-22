"""QCE prototype: fail-closed Linux sandbox via WSL2 + bubblewrap."""
from __future__ import annotations
import shutil, subprocess
from dataclasses import dataclass
from pathlib import Path
class QCEError(RuntimeError): pass
@dataclass
class RuntimeStatus:
    wsl: bool
    distributions: list[str]
    selected_distribution: str | None
    bubblewrap: bool
    ready: bool
    reason: str
def _wsl_path(): return shutil.which("wsl.exe") or shutil.which("wsl")
def _run(args, timeout=10): return subprocess.run(args,capture_output=True,text=True,timeout=timeout)
def list_distributions():
    wsl=_wsl_path()
    if not wsl: return []
    p=_run([wsl,"--list","--quiet"])
    return [x.replace("\x00","").strip() for x in p.stdout.splitlines() if x.replace("\x00","").strip()] if p.returncode==0 else []
def doctor(distribution=None):
    wsl=_wsl_path(); distros=list_distributions() if wsl else []; selected=distribution or (distros[0] if distros else None)
    if not wsl: return RuntimeStatus(False,[],None,False,False,"WSL2 is not installed or not on PATH")
    if not selected: return RuntimeStatus(True,[],None,False,False,"No WSL Linux distribution is installed")
    p=_run([wsl,"-d",selected,"--exec","sh","-lc","command -v bwrap >/dev/null 2>&1 && command -v prlimit >/dev/null 2>&1"],15)
    ready=p.returncode==0
    return RuntimeStatus(True,distros,selected,ready,ready,"WSL2 + bubblewrap + prlimit available" if ready else "Install bubblewrap and util-linux (prlimit) in WSL; execution disabled")
def run(command,workspace,distribution=None,timeout=45,memory_mb=512,cpu_seconds=30):
    if not command: raise QCEError("A command after -- is required")
    if memory_mb<64 or memory_mb>4096: raise QCEError("memory_mb must be between 64 and 4096")
    if timeout<1 or timeout>300: raise QCEError("timeout must be between 1 and 300 seconds")
    status=doctor(distribution)
    if not status.ready: raise QCEError(status.reason)
    root=Path(workspace).resolve()
    if not root.is_dir(): raise QCEError(f"Workspace does not exist: {root}")
    wsl=_wsl_path(); wp=_run([wsl,"--","wslpath","-a",str(root)])
    if wp.returncode: raise QCEError("Could not translate workspace path into WSL")
    import shlex
    inner=["bwrap","--unshare-all","--die-with-parent","--new-session","--ro-bind","/","/","--dev","/dev","--proc","/proc","--tmpfs","/tmp","--ro-bind",wp.stdout.strip(),"/workspace","--chdir","/workspace","--setenv","HOME","/tmp","--","prlimit",f"--as={memory_mb*1024*1024}",f"--cpu={cpu_seconds}","--nproc=64","--",*command]
    script="exec "+" ".join(shlex.quote(x) for x in inner)
    try: p=subprocess.run([wsl,"-d",status.selected_distribution,"--exec","sh","-lc",script],capture_output=True,text=True,timeout=timeout)
    except subprocess.TimeoutExpired as e: raise QCEError(f"Container exceeded wall timeout ({timeout}s)") from e
    return {"returncode":p.returncode,"stdout":p.stdout[-20000:],"stderr":p.stderr[-20000:],"engine":"qce-wsl-bubblewrap","network":"isolated","workspace":"read-only","distribution":status.selected_distribution}
