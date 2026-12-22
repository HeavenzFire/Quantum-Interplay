"""Quantum CodeSpace: local IDE/API with Docker-only isolated execution."""
from __future__ import annotations
import argparse, json, os, secrets, shutil, subprocess, sys, threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

MAX_FILE_BYTES = 1_000_000
DEFAULT_IMAGE = "python:3.12-slim"

class SandboxError(RuntimeError): pass

def safe_path(root: Path, rel: str) -> Path:
    if not rel or "\\x00" in rel:
        raise ValueError("A relative file path is required")
    candidate = (root / rel).resolve()
    if candidate != root and root not in candidate.parents:
        raise ValueError("Path escapes the workspace")
    return candidate

def docker_available() -> bool:
    return shutil.which("docker") is not None

def run_in_sandbox(root: Path, rel_file: str, timeout: int = 20, image: str = DEFAULT_IMAGE) -> dict:
    if not docker_available():
        raise SandboxError("Docker is required. No unsandboxed execution fallback is provided.")
    target = safe_path(root, rel_file)
    if not target.is_file(): raise FileNotFoundError(rel_file)
    if target.suffix != ".py": raise ValueError("Initial runner supports Python files only")
    rel_container = target.relative_to(root).as_posix()
    cmd = ["docker", "run", "--rm", "--network=none", "--read-only", "--memory=256m", "--cpus=1", "--pids-limit=64", "--cap-drop=ALL", "--security-opt=no-new-privileges", "--user=65534:65534", "--tmpfs", "/tmp:rw,noexec,nosuid,size=32m", "-v", f"{root}:/workspace:ro", "-w", "/workspace", image, "python", "-I", rel_container]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=max(1, min(timeout, 120)))
    except subprocess.TimeoutExpired as exc:
        raise SandboxError(f"Execution exceeded {timeout}s timeout") from exc
    return {"returncode": p.returncode, "stdout": p.stdout[-20000:], "stderr": p.stderr[-20000:], "sandbox": "docker-isolated", "network": "disabled"}

class Server:
    def __init__(self, workspace: Path):
        self.workspace = workspace.resolve(); self.token = secrets.token_urlsafe(24)
    def handler(self):
        owner = self
        class H(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args): print("[codespace] " + fmt % args)
            def send(self, code, payload, ctype="application/json"):
                data = payload if isinstance(payload, bytes) else (json.dumps(payload).encode() if ctype == "application/json" else payload.encode())
                self.send_response(code); self.send_header("Content-Type", ctype); self.send_header("Content-Length", str(len(data))); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self' 'unsafe-inline'; script-src 'self' 'unsafe-inline'"); self.end_headers(); self.wfile.write(data)
            def body(self):
                n = int(self.headers.get("Content-Length", "0"))
                if n > MAX_FILE_BYTES: raise ValueError("Request too large")
                return json.loads(self.rfile.read(n) or b"{}")
            def do_GET(self):
                path = urlparse(self.path).path
                if path == "/" or path == "/index.html":
                    html = (Path(__file__).parent / "web" / "index.html").read_text(encoding="utf-8")
                    return self.send(200, html, "text/html; charset=utf-8")
                if path == "/api/health": return self.send(200, {"ok": True, "docker_available": docker_available(), "sandbox_ready": docker_available(), "workspace": str(owner.workspace)})
                if self.headers.get("X-CodeSpace-Token") != owner.token: return self.send(403, {"error":"Invalid session token"})
                if path == "/api/files":
                    files = [x.relative_to(owner.workspace).as_posix() for x in owner.workspace.rglob("*") if x.is_file() and ".git" not in x.parts and "__pycache__" not in x.parts][:500]
                    return self.send(200, {"files": files})
                if path.startswith("/api/file"):
                    from urllib.parse import parse_qs
                    rel = parse_qs(urlparse(self.path).query).get("path", [""])[0]; f = safe_path(owner.workspace, rel)
                    if not f.is_file(): return self.send(404, {"error":"File not found"})
                    if f.stat().st_size > MAX_FILE_BYTES: return self.send(413, {"error":"File too large"})
                    return self.send(200, {"path":rel,"content":f.read_text(encoding="utf-8")})
                return self.send(404, {"error":"Not found"})
            def do_POST(self):
                if self.headers.get("X-CodeSpace-Token") != owner.token: return self.send(403, {"error":"Invalid session token"})
                try:
                    data = self.body(); path = urlparse(self.path).path
                    if path == "/api/save":
                        rel = data.get("path", ""); content = data.get("content", "")
                        if not isinstance(content, str) or len(content.encode()) > MAX_FILE_BYTES: return self.send(413,{"error":"File too large"})
                        f = safe_path(owner.workspace, rel); f.parent.mkdir(parents=True, exist_ok=True); f.write_text(content, encoding="utf-8"); return self.send(200,{"saved":rel})
                    if path == "/api/run":
                        result = run_in_sandbox(owner.workspace, data.get("path", ""), int(data.get("timeout",20))); return self.send(200,result)
                    return self.send(404,{"error":"Not found"})
                except (ValueError, FileNotFoundError, SandboxError) as e: return self.send(400,{"error":str(e)})
                except Exception as e: return self.send(500,{"error":str(e)})
        return H

def serve(workspace: Path, host: str, port: int):
    if host not in ("127.0.0.1", "localhost", "::1"): raise SystemExit("Only loopback binding is supported in this initial release")
    app = Server(workspace); httpd = ThreadingHTTPServer((host, port), app.handler())
    print(f"Quantum CodeSpace: http://{host}:{port}"); print(f"Session token: {app.token}"); print(f"Workspace: {app.workspace}")
    print(f"Docker sandbox: {'available' if docker_available() else 'NOT AVAILABLE — execution disabled'}")
    try: httpd.serve_forever()
    except KeyboardInterrupt: print("Stopping CodeSpace")
    finally: httpd.server_close()

def main():
    ap=argparse.ArgumentParser(prog="codespace", description="Quantum CodeSpace hybrid IDE + isolated sandbox CLI")
    sub=ap.add_subparsers(dest="command", required=True)
    s=sub.add_parser("serve", help="Start the local browser IDE/API"); s.add_argument("--workspace",default="."); s.add_argument("--host",default="127.0.0.1"); s.add_argument("--port",type=int,default=8765)
    r=sub.add_parser("run",help="Run a Python file in the Docker sandbox"); r.add_argument("file"); r.add_argument("--workspace",default="."); r.add_argument("--timeout",type=int,default=20)
    h=sub.add_parser("doctor",help="Check runtime prerequisites")
    a=ap.parse_args()
    if a.command=="serve": serve(Path(a.workspace),a.host,a.port)
    elif a.command=="doctor": print(json.dumps({"python":sys.version.split()[0],"docker_available":docker_available(),"sandbox_ready":docker_available()},indent=2)); sys.exit(0 if docker_available() else 2)
    elif a.command=="run":
        try:
            out=run_in_sandbox(Path(a.workspace).resolve(),a.file,a.timeout); print(out["stdout"],end=""); print(out["stderr"],file=sys.stderr,end=""); sys.exit(out["returncode"])
        except Exception as e: print(f"codespace: {e}",file=sys.stderr); sys.exit(2)
if __name__=="__main__": main()