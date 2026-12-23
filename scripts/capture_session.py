#!/usr/bin/env python3
"""Append concise, idempotent, summary-only ChatGPT session records to MyMe."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo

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
    result = []
    for item in value:
        if not isinstance(item, str):
            raise ValueError(f"Every item in '{field}' must be a string.")
        cleaned = clean_text(item, field=field, limit=MAX_ITEM_CHARS)
        if cleaned:
            result.append(cleaned)
    return result


def normalize(payload: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(payload, dict):
        raise ValueError("The JSON root must be an object.")
    unknown = set(payload) - ALLOWED_FIELDS
    if unknown:
        raise ValueError(
            "Unsupported field(s): " + ", ".join(sorted(unknown))
            + ". MyMe stores summaries only; full transcripts are not accepted."
        )
    summary = clean_text(payload.get("summary", ""), field="summary", limit=MAX_SUMMARY_CHARS)
    if not summary:
        raise ValueError("'summary' is required and cannot be empty.")
    result: dict[str, Any] = {
        "title": clean_text(payload.get("title", "ChatGPT session"), field="title", limit=120) or "ChatGPT session",
        "summary": summary,
        "project": clean_text(payload.get("project", ""), field="project", limit=200),
        "topics": clean_list(payload.get("topics"), field="topics"),
        "decisions": clean_list(payload.get("decisions"), field="decisions"),
        "outcome": clean_list(payload.get("outcome"), field="outcome"),
        "next_steps": clean_list(payload.get("next_steps"), field="next_steps"),
        "evidence": clean_list(payload.get("evidence"), field="evidence"),
        "confidence": clean_text(payload.get("confidence", "summary supplied in conversation"), field="confidence", limit=160),
    }
    return result


def fingerprint(payload: dict[str, Any]) -> str:
    normalized = normalize(payload)
    canonical = json.dumps(normalized, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:20]


def render(payload: dict[str, Any], now: datetime | None = None) -> str:
    data = normalize(payload)
    marker = fingerprint(data)
    timestamp = now or datetime.now(TZ)
    lines = [
        f"<!-- myme-session:{marker} -->",
        f"## {timestamp:%H:%M:%S} — {data['title']}",
        f"- **Summary:** {data['summary']}",
    ]
    if data["project"]:
        lines.append(f"- **Project:** {data['project']}")
    for field, label in (
        ("topics", "Topics"), ("decisions", "Decisions"),
        ("outcome", "Outcome"), ("next_steps", "Next steps"),
        ("evidence", "Evidence"),
    ):
        if data[field]:
            lines.append(f"- **{label}:**")
            lines.extend(f"  - {item}" for item in data[field])
    lines.extend([
        f"- **Confidence:** {data['confidence']}",
        "- **Storage mode:** summary only; no transcript stored.",
    ])
    return "\n".join(lines) + "\n"


def append_entry(root: Path, payload: dict[str, Any], now: datetime | None = None) -> tuple[Path, bool]:
    timestamp = now or datetime.now(TZ)
    entry = render(payload, now=timestamp)
    marker = entry.splitlines()[0]
    target = root / "journal" / timestamp.strftime("%Y") / timestamp.strftime("%m") / f"{timestamp:%Y-%m-%d}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_text(
            f"# {timestamp:%Y-%m-%d} — Daily Activity Log\n\nTimezone: Asia/Ho_Chi_Minh\n",
            encoding="utf-8",
        )
    existing = target.read_text(encoding="utf-8")
    if marker in existing:
        return target, False
    with target.open("a", encoding="utf-8") as handle:
        handle.write("\n" + entry)
    return target, True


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
        target, created = append_entry(args.root, payload)
        if created:
            print(f"Appended summary-only entry to {target}")
        else:
            print(f"Duplicate summary skipped; already present in {target}")
        return 0
    except (OSError, json.JSONDecodeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
