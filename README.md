# MyMe — Personal Activity & Knowledge Journal

A privacy-conscious journal for recording work sessions, decisions, experiments, project progress, and follow-up actions observed in conversations and connected tools.

## Operating principles

- **Evidence first:** separate observed facts from interpretation and assumptions.
- **No invented activity:** never claim to observe device activity, browser history, files, or conversations unavailable in the current session or through explicitly connected sources.
- **Traceability:** include timestamps (Asia/Ho_Chi_Minh), source, project/repository, outcome, and links where available.
- **Privacy:** exclude passwords, tokens, API keys, personal secrets, and sensitive personal data. Prefer concise session summaries over full transcripts.
- **Append-oriented:** preserve prior entries; record corrections as amendments.
- **Human review:** mark uncertain or inferred statements clearly.

## Repository layout

- `journal/YYYY/MM/YYYY-MM-DD.md` — daily activity log.
- `projects/README.md` — project index and current status.
- `decisions/README.md` — durable decisions and rationale.
- `templates/daily-log.md` — entry template.
- `automation/` — automation design and setup notes.
- `scripts/record_event.py` — GitHub event recorder.
- `scripts/capture_session.py` — structured JSON session-summary capture CLI.
- `schemas/session-summary.example.json` — session summary example.
- `tests/` — automated tests.

## Capture modes

1. **GitHub event automation:** records repository pushes, PRs, issues, and releases.
2. **Actions manual dispatch:** accepts a short session summary from the GitHub Actions UI.
3. **Structured local capture:** run `python scripts/capture_session.py session.json --root .`; use `--dry-run` to preview.

## Automation boundary

MyMe does not independently read all ChatGPT conversations or monitor the user's computer in the background. Fully automatic conversation capture requires a separately authorized integration that sends a structured summary to MyMe. See [MyMe v2 session capture](automation/V2-SESSION-CAPTURE.md).

## Timezone

Use `Asia/Ho_Chi_Minh` unless an entry's source specifies another timezone.
