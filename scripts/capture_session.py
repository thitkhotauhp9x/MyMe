#!/usr/bin/env python3
"""Append a concise, summary-only ChatGPT session record to the MyMe journal.

The input must be a small JSON object. Full transcripts and arbitrary fields are
rejected. This tool does not connect to or read ChatGPT conversation history.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
from typing import Any

TZ = ZoneInfo("Asia/Ho_Chi_Minh")
MAX_INPUT_BYTES = 16_384
MAX_SUMMARY_CHARS = 1_500
MAX_ITEM_CHARS = 300
MAX_LIST_ITEMS = 8
ALLOWED_FIELDS = {
    "title", "summary", "project", "topics", "decisions",
    "outcome", "next_steps", "evidence", "confidence",
}
SECRET_PATTERNS = (
    re.compile(r"(?i)\b(api[_-]?key|access[_-]?token|refresh[_-]?token|password|client[_-]?secret)\s*[:=]\s*[^\s,;]+"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bgithub_pat_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
)


def clean_text(value: Any, *, field: str, limit: int) -> str:
    if not isinstance(value, str):
        raise ValueError(f"'{field}' must be a string.")
    text = " ".join(value.replace("\x00", "").split())
    for pattern in SECRET_PATTERNS:
        text = pattern.sub("[REDACTED]", text)
    return text[:limit]


def clean_list(value: Any, *, field: str) -> list[str]:
    if value is None:
        return []
    if not isinstance(value, list):
        raise ValueError(f"'{field}' must be a JSON array of strings.")
    if len(value) > MAX_LIST_ITEMS:
        raise ValueError(f"'{field}' may contain at most {MAX_LIST_ITEMS} items.")
    return [
        clean_text(item, field=field, limit=MAX_ITEM_CHARS)
        for item in value
        if isinstance(item, str) and item.strip()
    ]


def render(payload: dict[str, Any], now: datetime | None = None) -> str:
    if not isinstance(payload, dict):
        raise ValueError("The JSON root must be an object.")
    unknown = set(payload) - ALLOWED_FIELDS
    if unknown:
        raise ValueError(
            "Unsupported field(s): " + ", ".join(sorted(unknown))
            + ". MyMe stores summaries only; full transcripts are not accepted."
        )
    summary = clean_text(
        payload.get("summary", ""),
        field="summary",
        limit=MAX_SUMMARY_CHARS,
    )
    if not summary:
        raise ValueError("'summary' is required and cannot be empty.")

    timestamp = now or datetime.now(TZ)
    title = clean_text(payload.get("title", "ChatGPT session"), field="title", limit=120)
    lines = [
        f"## {timestamp:%H:%M:%S} — {title or 'ChatGPT session'}",
        f"- **Summary:** {summary}",
    ]
    project = payload.get("project")
    if project:
        lines.append(f"- **Project:** {clean_text(project, field='project', limit=200)}")
    for field, label in (
        ("topics", "Topics"),
        ("decisions", "Decisions"),
        ("outcome", "Outcome"),
        ("next_steps", "Next steps"),
        ("evidence", "Evidence"),
    ):
        items = clean_list(payload.get(field), field=field)
        if items:
            lines.append(f"- **{label}:**")
            lines.extend(f"  - {item}" for item in items)
    confidence = payload.get("confidence", "summary supplied in conversation")
    lines.append(
        f"- **Confidence:** {clean_text(confidence, field='confidence', limit=160)}"
    )
    lines.append("- **Storage mode:** summary only; no transcript stored.")
    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("json_file", type=Path, help="Summary-only JSON input")
    parser.add_argument("--root", type=Path, default=Path.cwd(), help="MyMe repository root")
    parser.add_argument("--dry-run", action="store_true", help="Preview without writing")
    args = parser.parse_args()
    try:
        if args.json_file.stat().st_size > MAX_INPUT_BYTES:
            raise ValueError(f"Input exceeds {MAX_INPUT_BYTES} bytes.")
        payload = json.loads(args.json_file.read_text(encoding="utf-8"))
        entry = render(payload)
        if args.dry_run:
            sys.stdout.write(entry)
            return 0
        now = datetime.now(TZ)
        target = (
            args.root / "journal" / now.strftime("%Y")
            / now.strftime("%m") / f"{now:%Y-%m-%d}.md"
        )
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_text(
                f"# {now:%Y-%m-%d} — Daily Activity Log\n\n"
                "Timezone: Asia/Ho_Chi_Minh\n",
                encoding="utf-8",
            )
        with target.open("a", encoding="utf-8") as handle:
            handle.write("\n" + entry)
        print(f"Appended summary-only entry to {target}")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
