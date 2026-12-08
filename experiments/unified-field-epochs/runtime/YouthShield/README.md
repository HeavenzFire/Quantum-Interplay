# HeavenzFire Youth Shield — Core v0.1

Local, data-minimized safeguarding workflow core. This is an engineering prototype, not a hotline, case-management system, mandated-reporting substitute, or emergency service.

## Current scope
- Validates structured safeguarding categories, reporter-selected urgency, and authorized channel types.
- Generates opaque case IDs and timestamps.
- Always requires human review; the model makes no risk or abuse determination.
- Emits immediate emergency guidance when a reporter marks a situation immediate.
- Produces SHA-256 chained audit events containing metadata only.

## Explicit exclusions
No names, dates of birth, phone numbers, addresses, precise locations, free-text narratives, images, device identifiers, social-media monitoring, network listener, public endpoint, external messaging, or automatic report submission.

## Run tests
From this directory, run: node --test .\youth-shield-core.test.cjs

## Before any real-world pilot
Require a qualified child-safeguarding lead, jurisdiction-specific legal review, mandated-reporting procedures, authenticated role-based access, encryption and retention policy, incident response, independent security review, and agreements with receiving organizations. Never enter real child information into this prototype.

If a child or anyone else is in immediate danger, contact emergency services now; do not wait for this software.
