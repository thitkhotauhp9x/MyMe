# Automation Model

## Available capture modes

1. **GitHub events:** repository activity is captured through GitHub Actions.
2. **Manual session summaries:** workflow_dispatch accepts a concise summary from the GitHub Actions form.
3. **Structured session summaries:** `scripts/capture_session.py` converts an explicitly supplied JSON summary into a dated Markdown entry. Use `--dry-run` to preview before writing.

## What is not automatically visible

- Other ChatGPT conversations unless their content is supplied or exposed through an authorized integration.
- Local computer activity, browser history, keystrokes, files, or other applications.
- Work performed between assistant invocations.
- Background activity after an assistant response.

## Security and reliability

- Keep `journal/` append-oriented and date-partitioned.
- Use least-privilege GitHub permissions.
- Store credentials in GitHub Actions Secrets or a secure local secret store; never write them into journal files.
- Sanitize inputs and exclude full transcripts, commit diffs, issue bodies, and PR bodies by default.
- Validate source, timestamp, and repository identity.
- Add idempotency keys before enabling webhook retries or external event ingestion.
- Review summaries before committing; secret redaction is best-effort, not a guarantee.

## Next integration step

To capture a session without opening Actions manually, a trusted caller must submit a structured summary to an authenticated ingestion endpoint or trigger GitHub's workflow-dispatch API. The current ChatGPT session does not expose a background event hook that automatically sends every conversation to GitHub. Do not deploy a public unauthenticated endpoint.

See [V2 session capture](V2-SESSION-CAPTURE.md) for the staged implementation and privacy boundary.
