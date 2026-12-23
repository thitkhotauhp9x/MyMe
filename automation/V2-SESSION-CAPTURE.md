# MyMe v2 — Session Capture

## Goal

Capture a concise, structured record of a ChatGPT work session without copying full transcripts by default.

## Current working capability

The repository now supports:
- Automatic GitHub repository-event journaling through GitHub Actions.
- Manual workflow-dispatch summaries.
- A local JSON-to-Markdown session capture CLI: `python scripts/capture_session.py session.json --root .`.
- Dry-run preview: `python scripts/capture_session.py session.json --root . --dry-run`.

## Session JSON format

See `schemas/session-summary.example.json`. Allowed fields:
`title`, `objective`, `project`, `source`, `actions`, `outcome`, `decisions`, `next_steps`, `evidence`, `confidence`.

The tool rejects unknown fields, limits field lengths, and redacts common token/secret patterns. This is defense-in-depth, not a guarantee that all sensitive content is detected. Review summaries before committing.

## Automation boundary and integration roadmap

### Stage A — Available now
- GitHub events are captured automatically.
- A session summary can be supplied through the existing Actions workflow-dispatch form.
- A structured JSON summary can be appended locally using the CLI.

### Stage B — External conversation handoff
To make capture happen without opening Actions manually, a trusted caller must submit a structured summary to a MyMe ingestion endpoint or trigger GitHub's workflow-dispatch API. That requires an explicitly configured integration and a narrowly scoped credential stored outside the repository. The current ChatGPT session does not expose a background event hook that automatically sends every conversation to GitHub.

### Stage C — Fully automated ingestion
A separate authorized integration must define:
- Which conversations are eligible (all chats vs selected projects).
- Whether to store summaries only or full transcripts.
- Redaction and retention policy.
- Duplicate detection and retry behavior.
- Authentication, credential rotation, and audit trail.

Do not deploy a public unauthenticated ingestion endpoint. Do not commit access tokens or exported conversation archives to this repository.
