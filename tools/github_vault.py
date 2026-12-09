#!/usr/bin/env python3
"""Local-first, integrity-checked snapshots with guarded GitHub publishing."""
from __future__ import annotations
import argparse, hashlib, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request
from datetime import datetime, timezone
from pathlib import Path, PurePosixPath

EXCLUDED_NAMES={".git",".hg",".svn","__pycache__",".pytest_cache",".mypy_cache",".venv","venv","node_modules",".idea",".vscode","cache","caches","tmp","temp","secrets","credentials"}
EXCLUDED_SUFFIXES={".pyc",".pyo",".log",".tmp",".swp"}
EXCLUDED_FILES={".env",".env.local",".env.production","id_rsa","id_ed25519","credentials.json","secrets.json","token.json"}
SECRET_PATTERNS=[
 re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
 re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}\b"),
 re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
 re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
 re.compile(r"(?i)\b(password|passwd|client_secret|access_token)\s*[:=]\s*['\"][^'\"]{8,}"),
]
MAX_FILE_BYTES=25*1024*1024
MANIFEST="manifest.json"

class VaultError(RuntimeError): pass

def sha256_file(path: Path) -> str:
 digest=hashlib.sha256()
 with path.open("rb") as stream:
  for chunk in iter(lambda:stream.read(1024*1024),b""): digest.update(chunk)
 return digest.hexdigest()

def excluded(rel: Path) -> bool:
 parts={part.lower() for part in rel.parts}; name=rel.name.lower()
 return bool(parts & EXCLUDED_NAMES) or name in EXCLUDED_FILES or rel.suffix.lower() in EXCLUDED_SUFFIXES

def reject_secrets(path: Path) -> None:
 if path.stat().st_size>2*1024*1024: return
 try: sample=path.read_text(encoding="utf-8")
 except (UnicodeDecodeError,OSError): return
 for pattern in SECRET_PATTERNS:
  if pattern.search(sample): raise VaultError(f"Possible credential detected in {path.name}; snapshot refused.")

def create_snapshot(source: Path, repo: Path, destination: str="vault/snapshots") -> Path:
 source=source.expanduser().resolve(); repo=repo.expanduser().resolve()
 if not source.is_dir(): raise VaultError(f"Source directory does not exist: {source}")
 if not repo.is_dir() or not (repo/".git").exists(): raise VaultError(f"Repository root must be a Git working tree: {repo}")
 dest=PurePosixPath(destination)
 if dest.is_absolute() or ".." in dest.parts: raise VaultError("Snapshot destination must be a safe repository-relative path.")
 entries=[]
 for item in sorted(source.rglob("*")):
  if item.is_symlink() or not item.is_file(): continue
  rel=item.relative_to(source)
  if excluded(rel): continue
  size=item.stat().st_size
  if size>MAX_FILE_BYTES: raise VaultError(f"File exceeds {MAX_FILE_BYTES} byte safety limit: {rel}")
  reject_secrets(item); entries.append((item,rel.as_posix(),size))
 if not entries: raise VaultError("No eligible files found; refusing to create an empty snapshot.")
 digest_input="".join(f"{name}:{size}:{sha256_file(path)}\n" for path,name,size in entries)
 snapshot_hash=hashlib.sha256(digest_input.encode()).hexdigest()
 stamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
 snapshot_id=f"{stamp}-{snapshot_hash[:10]}"
 target=repo.joinpath(*dest.parts,snapshot_id)
 target.mkdir(parents=True,exist_ok=False)
 records=[]
 try:
  for src,name,size in entries:
   out=target.joinpath(*PurePosixPath(name).parts); out.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(src,out)
   records.append({"path":name,"size":size,"sha256":sha256_file(out)})
  manifest={"schema":"heavenzfire.github-vault/v1","snapshot_id":snapshot_id,"created_at":datetime.now(timezone.utc).isoformat(),"source_label":source.name,"file_count":len(records),"total_bytes":sum(x["size"] for x in records),"files":records}
  (target/MANIFEST).write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")
  verify_snapshot(target); return target
 except Exception:
  shutil.rmtree(target,ignore_errors=True); raise

def verify_snapshot(snapshot: Path) -> dict:
 snapshot=snapshot.resolve(); mp=snapshot/MANIFEST
 if not mp.is_file(): raise VaultError("Snapshot manifest is missing.")
 manifest=json.loads(mp.read_text(encoding="utf-8"))
 if manifest.get("schema")!="heavenzfire.github-vault/v1": raise VaultError("Unsupported snapshot manifest schema.")
 seen=set()
 for row in manifest.get("files",[]):
  rel=PurePosixPath(row["path"])
  if rel.is_absolute() or ".." in rel.parts or row["path"] in seen: raise VaultError("Manifest contains an unsafe or duplicate path.")
  seen.add(row["path"]); fp=snapshot.joinpath(*rel.parts)
  if not fp.is_file() or fp.is_symlink(): raise VaultError(f"Snapshot file missing or unsafe: {row['path']}")
  if fp.stat().st_size!=row["size"] or sha256_file(fp)!=row["sha256"]: raise VaultError(f"Integrity check failed: {row['path']}")
 if len(seen)!=manifest.get("file_count"): raise VaultError("Manifest file count does not match its entries.")
 return manifest

def git(repo: Path,*args: str,check=True):
 result=subprocess.run(["git","-C",str(repo),*args],text=True,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
 if check and result.returncode: raise VaultError(f"git {' '.join(args)} failed: {result.stderr.strip()}")
 return result

def repo_slug(repo: Path) -> str:
 remote=git(repo,"remote","get-url","origin").stdout.strip()
 match=re.search(r"github\.com[:/]([^/]+/[^/]+?)(?:\.git)?$",remote)
 if not match: raise VaultError("origin must point to github.com/owner/repository.")
 return match.group(1)

def check_visibility(repo: Path,allow_public: bool) -> None:
 slug=repo_slug(repo); token=os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN")
 req=urllib.request.Request(f"https://api.github.com/repos/{slug}",headers={"Accept":"application/vnd.github+json","User-Agent":"HeavenzFire-GitHub-Vault"})
 if token: req.add_header("Authorization",f"Bearer {token}")
 try:
  with urllib.request.urlopen(req,timeout=15) as response: metadata=json.loads(response.read().decode())
 except (urllib.error.URLError,urllib.error.HTTPError) as exc:
  raise VaultError("Could not verify GitHub visibility. Set GH_TOKEN/GITHUB_TOKEN with repository read access; refusing to publish.") from exc
 if not metadata.get("private",False) and not allow_public:
  raise VaultError(f"{slug} is public. Use a private repository for private data, or explicitly pass --allow-public.")

def publish_snapshot(repo: Path,snapshot: Path,branch: str,allow_public: bool) -> str:
 repo=repo.resolve(); snapshot=snapshot.resolve()
 try: relative=snapshot.relative_to(repo).as_posix()
 except ValueError as exc: raise VaultError("Snapshot must be inside the selected repository.") from exc
 verify_snapshot(snapshot); check_visibility(repo,allow_public)
 current=git(repo,"branch","--show-current").stdout.strip()
 if current!=branch:
  local=git(repo,"show-ref","--verify",f"refs/heads/{branch}",check=False)
  if local.returncode==0: git(repo,"switch",branch)
  else:
   remote=git(repo,"ls-remote","--heads","origin",branch,check=False)
   if remote.returncode==0 and remote.stdout.strip():
    git(repo,"fetch","origin",branch); git(repo,"switch","--track",f"origin/{branch}")
   else: git(repo,"switch","-c",branch)
 git(repo,"add","--",relative)
 staged=git(repo,"diff","--cached","--quiet",check=False)
 if staged.returncode==1: git(repo,"commit","-m",f"Vault snapshot: {snapshot.name}")
 elif staged.returncode!=0: raise VaultError("Could not inspect staged Git changes.")
 error=""
 for attempt in range(3):
  pushed=git(repo,"push","-u","origin",branch,check=False)
  if pushed.returncode==0: return git(repo,"rev-parse","HEAD").stdout.strip()
  error=pushed.stderr.strip()
  if attempt<2: time.sleep(2**attempt)
 raise VaultError(f"Push failed after 3 attempts. Local commit is preserved. {error}")

def main(argv=None) -> int:
 parser=argparse.ArgumentParser(description="Create, verify, and publish GitHub Vault snapshots.")
 sub=parser.add_subparsers(dest="command",required=True)
 p=sub.add_parser("snapshot"); p.add_argument("--source",required=True,type=Path); p.add_argument("--repo",required=True,type=Path); p.add_argument("--destination",default="vault/snapshots")
 p=sub.add_parser("verify"); p.add_argument("snapshot",type=Path)
 p=sub.add_parser("publish"); p.add_argument("--repo",required=True,type=Path); p.add_argument("--snapshot",required=True,type=Path); p.add_argument("--branch",default="vault/snapshots"); p.add_argument("--allow-public",action="store_true")
 args=parser.parse_args(argv)
 try:
  if args.command=="snapshot":
   path=create_snapshot(args.source,args.repo,args.destination); result={"status":"snapshot_created","path":str(path)}
  elif args.command=="verify":
   m=verify_snapshot(args.snapshot); result={"status":"verified","snapshot_id":m["snapshot_id"],"file_count":m["file_count"],"total_bytes":m["total_bytes"]}
  else:
   sha=publish_snapshot(args.repo,args.snapshot,args.branch,args.allow_public); result={"status":"pushed","commit":sha,"branch":args.branch}
  print(json.dumps(result,indent=2)); return 0
 except (VaultError,OSError,ValueError,json.JSONDecodeError) as exc:
  print(json.dumps({"status":"error","error":str(exc)}),file=sys.stderr); return 2

if __name__=="__main__": raise SystemExit(main())
