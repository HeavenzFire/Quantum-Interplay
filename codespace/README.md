# Quantum CodeSpace

A local browser IDE + CLI + Docker-isolated execution bridge for Quantum-Interplay.

## Requirements
- Python 3.10+
- Docker Engine/Desktop running (execution is deliberately disabled without Docker)
- Pull the runner image once: `docker pull python:3.12-slim`

## Start
From the repository root:

```powershell
python -m codespace serve --workspace . --port 8765
```

Open `http://127.0.0.1:8765`, paste the session token printed in the terminal, then edit/save/run Python files. The API binds to loopback only.

## CLI

```powershell
python -m codespace doctor
python -m codespace run benchmarks/example.py --workspace . --timeout 30
```

## Sandbox boundary

The runner uses a disposable Docker container with no network, read-only workspace mount, read-only root filesystem, bounded memory/CPU/PIDs, dropped Linux capabilities, `no-new-privileges`, non-root UID, and a small `/tmp` tmpfs. There is no unsandboxed fallback. This is a first-stage local sandbox, not a hostile multi-tenant execution service; production cloud deployment needs a hardened VM/microVM boundary, per-job identity, quotas, audit logs, and a managed queue.

## Current scope

- Browser file explorer/editor, save and run
- Python-only runner
- Local CLI and health/doctor check
- Loopback-only HTTP API with per-process session token

Not yet implemented: multi-user auth, remote/cloud workspaces, persistent job queue, terminal streaming, language plugins, agent orchestration, microVM backend.