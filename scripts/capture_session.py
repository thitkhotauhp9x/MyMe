#!/usr/bin/env python3
"""Convert an explicitly supplied session-summary JSON into a MyMe daily log entry.

This tool does not read ChatGPT history. It accepts a small, user/assistant-supplied
structured summary and appends it to the local journal checkout.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
SECRET_PATTERNS = [
    re.compile(r"(?i)(api[_-]?key|access[_-]?token|refresh[_-]?token|password|secret)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
]
ALLOWED_FIELDS = {"title", "objective", "project", "source", "actions", "outcome", "decisions", "next_steps", "evidence", "confidence"}


def safe(value: object, limit: int = 1200) -> str:
    text = " ".join(str(value).replace("\x00", "").split())
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text[:limit]


def bullet_list(value: object) -> list[str]:
    if value is None or value == "":
        return []
    items = value if isinstance(value, list) else [value]
    return [f"- {safe(item)}" for item in items if safe(item)]


def render(payload: dict, now: datetime | None = None) -> str:
    unknown = set(payload) - ALLOWED_FIELDS
    if unknown:
        raise ValueError(f"Unsupported fields: {', '.join(sorted(unknown))}")
    title = safe(payload.get("title") or "ChatGPT session", 160)
    lines = [
        f"## {(now or datetime.now(TZ)):%H:%M:%S} — {title}",
        f"- **Objective:** {safe(payload.get('objective') or 'Record a conversation session')}",
        f"- **Source:** {safe(payload.get('source') or 'ChatGPT session', 200)}",
    ]
    if payload.get("project"):
        lines.append(f"- **Project:** {safe(payload['project'], 300)}")
    for field, label in [
        ("actions", "Actions performed"),
        ("outcome", "Outcome"),
        ("decisions", "Decisions"),
        ("next_steps", "Next steps"),
        ("evidence", "Evidence"),
    ]:
        value = payload.get(field)
        if value:
            lines.append(f"- **{label}:**")
            lines.extend(f"  {item}" for item in bullet_list(value))
    lines.append(f"- **Confidence:** {safe(payload.get('confidence') or 'user/assistant-supplied summary', 200)}")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_file", type=Path, help="JSON session summary")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="MyMe repository root")
    parser.add_argument("--dry-run", action="store_true", help="Print entry without writing")
    args = parser.parse_args()
    try:
        payload = json.loads(args.json_file.read_text(encoding="utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("The JSON root must be an object.")
        entry = render(payload)
        if args.dry_run:
            sys.stdout.write(entry)
            return 0
        now = datetime.now(TZ)
        target = args.root / "journal" / now.strftime("%Y") / now.strftime("%m") / f"{now:%Y-%m-%d}.md"
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(f"# {now:%Y-%m-%d} — Daily Activity Log\n\nTimezone: Asia/Ho_Chi_Minh\n", encoding="utf-8")
        with target.open("a", encoding="utf-8") as handle:
            handle.write("\n" + entry)
        print(f"Appended session entry to {target}")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
