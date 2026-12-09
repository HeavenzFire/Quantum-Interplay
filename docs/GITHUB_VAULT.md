# GitHub Vault: local-first snapshots

GitHub Vault creates a filtered local snapshot, records SHA-256 hashes in a
manifest, verifies the copy, and can then commit and push only that snapshot.
A local snapshot or commit is not reported as a successful remote backup;
publish succeeds only after Git push succeeds.

## Safety model

- Never point this at credential stores, browser profiles, private keys, or secret directories.
- .env files, common credential filenames, caches, dependency folders, symlinks,
  and temporary files are excluded.
- Credential-like text in UTF-8 files stops the entire snapshot; files are capped at 25 MiB.
- Files larger than 25 MiB are rejected.
- The manifest records each included path, byte count, and SHA-256.
- Publishing checks repository visibility through the GitHub API. Public
  repositories are rejected unless --allow-public is explicitly supplied.
- Use a dedicated private GitHub repository for private project data.
  GitHub Vault does not encrypt snapshots; repository privacy is not encryption.

## Requirements

Python 3.10+, Git, an authenticated Git remote, and GH_TOKEN or GITHUB_TOKEN
with permission to read repository metadata when publishing.

## Create and verify

From the repository root:

    python tools/github_vault.py snapshot --source "C:\path\to\approved\results" --repo .
    python tools/github_vault.py verify "vault\snapshots\<snapshot-id>"

The snapshot command prints its exact destination. Review its contents before
publishing.

## Publish

    $env:GH_TOKEN = "<token from your secure credential manager>"
    python tools/github_vault.py publish --repo . --snapshot "vault\snapshots\<snapshot-id>" --branch vault/snapshots

Do not paste tokens into source files, command history, chat, or snapshot data.
Prefer Git Credential Manager for Git push authentication. The environment
token is used only to verify repository visibility.

For data intentionally meant to be public, add --allow-public only after
reviewing the snapshot. Never use that override for private or personal data.

## Recovery

Fetch or clone the repository, then verify the desired snapshot before restore.
Copy only the required files from a verified snapshot into a clean destination.
Never restore a snapshot that fails verification.

## Current limits

This first version is snapshot, publish, and verify; it is not continuous
filesystem monitoring, database backup, encryption, or a multi-repository
scheduler. It does not automatically upload arbitrary home directories or
connected-app data.
