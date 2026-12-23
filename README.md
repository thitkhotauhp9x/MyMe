# MyMe — Activity Journal

A journal for recording work sessions, decisions, experiments, project progress, and follow-up actions observed in conversations and connected tools.

## Operating principles

- **Evidence first:** separate observed facts from interpretation and assumptions.
- **No invented activity:** never claim to observe device activity, browser history, files, or conversations unavailable in the current session or through explicitly connected sources.
- **Traceability:** include timestamps (Asia/Ho_Chi_Minh), source, project/repository, outcome, and links where available.
- **Privacy:** exclude passwords, tokens, API keys, personal secrets, and sensitive personal data.
- **Append-oriented:** preserve prior entries; record corrections as amendments.
- **Human review:** mark uncertain or inferred statements clearly.

## Repository layout

- `journal/YYYY/MM/YYYY-MM-DD.md` — daily activity log.
- `projects/README.md` — project index and current status.
- `decisions/README.md` — durable decisions and rationale.
- `templates/daily-log.md` — entry template.
- `automation/README.md` — supported automation model and setup notes.

## Entry format

Each entry should contain timestamp/timezone, objective, source, actions performed, outcome and verification evidence, decisions/blockers/next step, and confidence label: observed / user-reported / inferred / unverified.

## Automation boundary

The assistant can write entries to this repository when asked or when an available connected workflow explicitly invokes it. It does **not** continuously monitor ChatGPT, the user's computer, or other apps in the background. Recurring capture requires an explicit event source (such as GitHub webhooks or a scheduled workflow) with reviewed permissions and data scope.

## Timezone

Use `Asia/Ho_Chi_Minh` unless an entry's source specifies another timezone.
