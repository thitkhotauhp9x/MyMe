#!/usr/bin/env python3
"""Append privacy-conscious GitHub event metadata to the MyMe daily journal."""
from __future__ import annotations

import json
import os
import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
ROOT = Path(__file__).resolve().parents[1]
EVENT_NAME = os.environ.get("EVENT_NAME", "unknown")
EVENT_ACTION = os.environ.get("EVENT_ACTION", "")
EVENT_PATH = os.environ.get("EVENT_PATH", "")
REPOSITORY = os.environ.get("REPOSITORY", "unknown")
RUN_URL = os.environ.get("RUN_URL", "")
RUN_ID = os.environ.get("RUN_ID", "")
SECRET_PATTERNS = (
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|client[_-]?secret)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
)


def read_event() -> dict:
    try:
        return json.loads(Path(EVENT_PATH).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def clean(value: str, limit: int = 500) -> str:
    # Prevent multiline log injection, redact common credentials, and keep entries compact.
    text = " ".join(value.replace("\x00", "").split())
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text[:limit]


def describe(event: dict) -> tuple[str, list[str]]:
    if EVENT_NAME == "workflow_dispatch":
        summary = clean(os.environ.get("MANUAL_SUMMARY", ""))
        project = clean(os.environ.get("MANUAL_PROJECT", ""))
        source = clean(os.environ.get("MANUAL_SOURCE", "manual"))
        details = [f"- **Source:** {source}"]
        if project:
            details.append(f"- **Project:** {project}")
        return summary or "Manual activity entry", details

    action = clean(EVENT_ACTION or "event")
    details = [f"- **Source:** GitHub Actions event `{EVENT_NAME}`"]
    if EVENT_NAME == "push":
        branch = clean(event.get("ref", ""))
        commits = event.get("commits", [])
        head = clean(event.get("after", ""))
        details += [
            f"- **Branch:** {branch}",
            f"- **Commit count:** {len(commits)}",
            f"- **Head commit:** {head}",
        ]
        return "Git push recorded", details
    if EVENT_NAME == "pull_request":
        pr = event.get("pull_request", {})
        details += [
            f"- **Action:** {action}",
            f"- **PR number:** {pr.get('number', 'unknown')}",
            f"- **PR URL:** {clean(pr.get('html_url', ''))}",
        ]
        return "Pull request activity recorded", details
    if EVENT_NAME == "issues":
        issue = event.get("issue", {})
        details += [
            f"- **Action:** {action}",
            f"- **Issue number:** {issue.get('number', 'unknown')}",
            f"- **Issue URL:** {clean(issue.get('html_url', ''))}",
        ]
        return "Issue activity recorded", details
    if EVENT_NAME == "release":
        release = event.get("release", {})
        details += [
            f"- **Action:** {action}",
            f"- **Tag:** {clean(release.get('tag_name', ''))}",
            f"- **Release URL:** {clean(release.get('html_url', ''))}",
        ]
        return "Release activity recorded", details
    if EVENT_NAME == "workflow_run":
        run = event.get("workflow_run", {})
        details += [
            f"- **Workflow:** {clean(run.get('name', ''))}",
            f"- **Conclusion:** {clean(run.get('conclusion', ''))}",
            f"- **Run URL:** {clean(run.get('html_url', ''))}",
        ]
        return "GitHub Actions workflow completed", details
    return f"GitHub {EVENT_NAME} activity recorded", details + [f"- **Action:** {action}"]


def append_entry(path: Path, entry: list[str], marker: str = "") -> bool:
    """Append an event once; return False when its run marker already exists."""
    if marker and path.exists() and marker in path.read_text(encoding="utf-8"):
        return False
    with path.open("a", encoding="utf-8") as handle:
        handle.write("\n".join(entry) + "\n")
    return True


def main() -> None:
    now = datetime.now(TZ)
    event = read_event()
    title, details = describe(event)
    path = ROOT / "journal" / now.strftime("%Y") / now.strftime("%m") / f"{now:%Y-%m-%d}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        path.write_text(
            f"# {now:%Y-%m-%d} — Daily Activity Log\n\nTimezone: Asia/Ho_Chi_Minh\n",
            encoding="utf-8",
        )
    marker = f"<!-- myme-event:{clean(RUN_ID, 100)} -->" if RUN_ID else ""
    entry = [
        "",
        marker,
        f"## {now:%H:%M:%S} — {clean(title)}",
        f"- **Objective:** Maintain an auditable activity history.",
        *details,
        f"- **Repository:** {clean(REPOSITORY)}",
        f"- **Workflow run:** {clean(RUN_URL or RUN_ID)}",
        "- **Actions performed:** Captured event metadata; no commit messages, issue bodies, PR bodies, or diffs are copied.",
        "- **Outcome:** Event metadata appended by automation.",
        "- **Verification evidence:** GitHub Actions run linked above.",
        "- **Confidence:** observed (GitHub event payload).",
    ]
    appended = append_entry(path, entry, marker)
    if not appended:
        print(f"Event {RUN_ID} already recorded; skipping duplicate.")


if __name__ == "__main__":
    main()
