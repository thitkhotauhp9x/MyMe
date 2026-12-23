# MyMe v2 — Summary-Only Session Capture

## Selected policy

**Option A — Summary only.** Store a concise session summary, project reference, topics, decisions, outcomes, next steps, and evidence links. Do not store full prompts, assistant responses, or conversation transcripts.

## Current capabilities

- GitHub repository events are recorded automatically by GitHub Actions.
- A short summary can be submitted through the Actions `workflow_dispatch` form.
- A structured JSON summary can be previewed and appended locally:
  ```bash
  python scripts/capture_session.py session.json --root . --dry-run
  python scripts/capture_session.py session.json --root .
  ```
- The accepted JSON shape is documented in `schemas/session-summary.example.json`.

## Data contract

Required:
- `summary`: one concise summary string.

Optional:
- `title`, `project`, `topics`, `decisions`, `outcome`, `next_steps`, `evidence`, `confidence`.

The CLI rejects unknown fields (including `transcript`), validates field types, caps input size and list lengths, and redacts common token patterns. Redaction is best-effort; never submit secrets. Review before committing.

## Automation boundary

The current ChatGPT session cannot subscribe to all future ChatGPT conversations or run a background callback. Therefore:
- GitHub events: automatic.
- Conversation summaries: can be written when explicitly supplied to MyMe or submitted through Actions.
- Automatic capture of every ChatGPT conversation: **not enabled**; it requires a separately authorized integration or supported export/handoff source.

Do not expose an unauthenticated ingestion endpoint or store a GitHub token in the repository. Any future handoff must use least-privilege credentials, duplicate protection, and explicit data-retention rules.
