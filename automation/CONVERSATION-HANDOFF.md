# Conversation Handoff Protocol

## Purpose

Record a concise, evidence-based summary of a ChatGPT work session in MyMe without storing the conversation transcript.

## Capture contract

At the end of a meaningful work session, the assistant prepares one summary object using `schemas/session-summary.schema.json` and appends one entry to the current daily journal:

`journal/YYYY/MM/YYYY-MM-DD.md`

The summary should contain:
- A short title and a concise summary of the objective, work, and result.
- Project/repository when applicable.
- Topics, decisions, outcomes, next steps, and evidence links where useful.
- A confidence label distinguishing observed facts from user-reported or unverified information.

Do not copy prompts, full assistant responses, private conversation excerpts, credentials, or unrelated personal details.

## Handoff methods

### Method 1 — Direct GitHub write from an authorized assistant integration

When a GitHub integration is available and authorized in the active session:
1. Read the current daily journal file and its current revision.
2. Prepare a summary-only entry.
3. Append the entry without rewriting prior entries.
4. Commit the change.
5. Read back the file or commit metadata to verify the write.
6. Report the exact commit and journal URL.

This is the preferred low-friction method for sessions where the integration is available. It is an action performed during the active session, not a background subscription to every ChatGPT conversation.

### Method 2 — Local CLI

Use `scripts/capture_session.py` with a JSON object conforming to the schema.

Preview:
```bash
python scripts/capture_session.py session.json --root . --dry-run
```

Append:
```bash
python scripts/capture_session.py session.json --root .
```

The CLI uses a deterministic content fingerprint to skip duplicate summaries for the same day.

### GitHub event writer reliability

The event workflow records push, same-repository pull request, issue, release, and manual-dispatch events. For pull requests originating from forks, tests still run but the journal-write step is skipped because GitHub restricts the write token for fork-triggered workflows. The workflow does not use `pull_request_target`. The event workflow uses bounded push retries instead of a single shared concurrency group. GitHub concurrency groups retain only one pending run per group, so a burst of events could otherwise replace an older pending run. Each workflow run is tagged in the journal with its unique run ID; rerunning the same workflow therefore does not append the same event twice. Push races are retried by fetching the latest `main`, regenerating the entry, and pushing again.

### Method 3 — GitHub Actions manual dispatch

Use the `MyMe Activity Journal` workflow and enter a short summary. This remains a fallback when a direct GitHub integration is not available.

## Automation boundary

The assistant can only write a summary when it is invoked in a conversation and has an authorized GitHub action available. It cannot silently observe all ChatGPT conversations, subscribe to future sessions, or run in the background from this repository.

True automatic capture of every conversation would require a supported ChatGPT export/event source or another explicitly authorized integration. Do not create a public unauthenticated webhook, embed a personal access token in source code, or claim that background capture is enabled when it is not.

## Privacy and integrity

- Summary-only by policy; no transcript retention.
- Reject unknown JSON fields, including `transcript`.
- Best-effort secret redaction is defense-in-depth, not a guarantee.
- Preserve existing journal content; append only.
- Include evidence URLs and confidence labels.
- A repeated identical summary on the same day is skipped by its content fingerprint.
