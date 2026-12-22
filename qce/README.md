# Quantum Container Engine (QCE) — prototype

QCE is our own container-management interface and sandbox policy layer. Its first backend is **WSL2 + bubblewrap + Linux resource limits**. It does not claim to reimplement the Linux kernel, OCI image format, or a complete Docker daemon.

## Windows prerequisites
- WSL2 and an installed Linux distribution.
- Inside the distribution: sudo apt-get update && sudo apt-get install -y bubblewrap util-linux
- Rootless user namespaces must work for bubblewrap. QCE refuses to run if prerequisites are absent.

## Commands
- python -m qce doctor
- python -m qce status
- python -m qce run --workspace . --timeout 45 --memory-mb 512 -- python3 -I -c "print('QCE online')"

## Initial policy
- bubblewrap creates isolated mount, PID, IPC, UTS, user and network namespaces (--unshare-all).
- Workspace is read-only at /workspace; /tmp is private tmpfs.
- Address-space, CPU-time and process-count limits use prlimit.
- Host supervisor enforces wall-clock timeout. No unsandboxed fallback.

This is a development prototype, not a hostile multi-tenant boundary. Validate WSL2 kernel/user namespace behavior on target host. Before cloud use, add dedicated VM/microVM trust boundaries, cgroup v2 quotas, seccomp, audit, signed images and cleanup.

## Roadmap
1. WSL2 sandbox backend and CLI (prototype).
2. OCI-compatible image store/import, immutable digests and layer cache.
3. Container lifecycle, job queue, logs, quotas and CodeSpace API integration.
4. Remote worker pool and hardened microVM backend.
