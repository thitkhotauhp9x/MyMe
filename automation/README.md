# Automation Model

## What can be captured

1. **Conversation summaries:** only content available in the active conversation or explicitly supplied context. A session summary can be committed when the assistant is invoked and GitHub write access is available.
2. **GitHub events:** repository activity can be captured through GitHub Actions or webhooks, subject to configured permissions and event payload scope.
3. **Scheduled reports:** GitHub Actions can periodically summarize repository events already available to the workflow.

## What is not automatically visible

- Other ChatGPT conversations unless their content is supplied or exposed through an authorized integration.
- Local computer activity, browser history, keystrokes, files, or other applications.
- Work performed between assistant invocations.
- Background activity after this response.

## Recommended architecture

- Keep `journal/` append-oriented and date-partitioned.
- Use a GitHub Actions workflow for repository events (push, pull_request, issues, releases, workflow_run).
- Use a dedicated least-privilege GitHub App/token, scoped only to this repository.
- Store secrets in GitHub Actions Secrets; never write credentials into journal files.
- Sanitize payloads and exclude commit diffs or comments by default where they may contain secrets or personal data.
- Add idempotency by recording source event IDs to avoid duplicate entries.
- Commit a daily summary only after validating the event timestamp and repository identity.

## Important limitation

A scheduled workflow does not grant access to ChatGPT conversation history. A separate explicit integration/export mechanism is required to send a conversation summary to this repository. No continuous monitoring is implied by the presence of this documentation.
