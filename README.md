# MyMe — Personal Activity & Knowledge Journal

A privacy-conscious journal for concise work-session summaries, decisions, experiments, project progress, and GitHub activity.

## Operating principles

- **Summary only:** store concise session summaries, never full ChatGPT transcripts.
- **Evidence first:** separate observed facts from interpretation and assumptions.
- **No invented activity:** do not claim to observe conversations, devices, files, or browser activity that are not available through an authorized source.
- **Traceability:** use Asia/Ho_Chi_Minh timestamps, project references, outcomes, and evidence links where available.
- **Privacy:** exclude passwords, tokens, API keys, personal secrets, and unrelated sensitive information.
- **Append-oriented:** preserve prior entries; record corrections as amendments.
- **Human review:** label user-reported, inferred, or unverified information.

## Repository layout

- `journal/YYYY/MM/YYYY-MM-DD.md` — daily activity log.
- `projects/README.md` — project index and current status.
- `decisions/README.md` — durable decisions and rationale.
- `templates/daily-log.md` — entry template.
- `automation/` — automation design and handoff protocol.
- `scripts/record_event.py` — GitHub event recorder.
- `scripts/capture_session.py` — summary-only JSON capture CLI with duplicate detection.
- `schemas/session-summary.schema.json` — strict JSON Schema.
- `schemas/session-summary.example.json` — example summary.
- `tests/` — automated tests.

## Capture modes

1. **GitHub event automation:** records repository pushes, PRs, issues, and releases.
2. **Direct authorized GitHub handoff:** an assistant with an authorized GitHub integration can append a summary during the active conversation and verify the commit. See [Conversation Handoff Protocol](automation/CONVERSATION-HANDOFF.md).
3. **Actions manual dispatch:** fallback for submitting a short summary through the GitHub Actions UI.
4. **Structured local capture:** run `python scripts/capture_session.py session.json --root .`; use `--dry-run` to preview. Identical summaries on the same day are skipped.

## Automation boundary

MyMe does not independently read all ChatGPT conversations or monitor the user's computer in the background. Direct GitHub handoff is performed during an active session when an authorized integration is available; it is not a background subscription to every future conversation. See [MyMe v2 session capture](automation/V2-SESSION-CAPTURE.md).

## Timezone

Use `Asia/Ho_Chi_Minh` unless an entry's source specifies another timezone.
