import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

MODULE = Path(__file__).parents[1] / "scripts" / "capture_session.py"
SPEC = importlib.util.spec_from_file_location("capture_session", MODULE)
capture_session = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(capture_session)


class CaptureSessionTests(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 12, 23, 15, 30, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        self.payload = {
            "title": "MyMe v2",
            "summary": "Implement summary-only session capture.",
            "project": "thitkhotauhp9x/MyMe",
            "topics": ["privacy", "session journal"],
            "decisions": ["Store summaries, not transcripts."],
            "outcome": ["CLI implemented."],
            "next_steps": ["Configure authorized handoff."],
            "evidence": ["https://github.com/thitkhotauhp9x/MyMe"],
        }

    def test_render_formats_summary_only_entry(self):
        rendered = capture_session.render(self.payload, now=self.now)
        self.assertIn("15:30:00", rendered)
        self.assertIn("MyMe v2", rendered)
        self.assertIn("**Summary:**", rendered)
        self.assertIn("Store summaries, not transcripts.", rendered)
        self.assertIn("Storage mode:** summary only", rendered)

    def test_redacts_common_secrets(self):
        payload = {"summary": "Use api_key=abc123 and ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"}
        rendered = capture_session.render(payload, now=self.now)
        self.assertNotIn("abc123", rendered)
        self.assertNotIn("ghp_", rendered)
        self.assertIn("[REDACTED]", rendered)

    def test_rejects_full_transcript_or_unknown_fields(self):
        with self.assertRaisesRegex(ValueError, "full transcripts are not accepted"):
            capture_session.render({"summary": "ok", "transcript": "private chat"})
        with self.assertRaises(ValueError):
            capture_session.render({"transcript": "private chat"})

    def test_requires_nonempty_summary(self):
        with self.assertRaisesRegex(ValueError, "summary.*required"):
            capture_session.render({"summary": "  "})

    def test_rejects_wrong_field_types(self):
        with self.assertRaisesRegex(ValueError, "must be a string"):
            capture_session.render({"summary": ["not", "a", "string"]})
        with self.assertRaisesRegex(ValueError, "JSON array of strings"):
            capture_session.render({"summary": "ok", "topics": "not-an-array"})
        with self.assertRaisesRegex(ValueError, "Every item"):
            capture_session.render({"summary": "ok", "topics": ["fine", 42]})

    def test_limits_list_size_and_item_length(self):
        with self.assertRaisesRegex(ValueError, "at most"):
            capture_session.render({"summary": "ok", "topics": ["x"] * 9})
        rendered = capture_session.render({"summary": "ok", "topics": ["x" * 500]})
        self.assertNotIn("x" * 301, rendered)

    def test_fingerprint_is_stable_and_changes_with_summary(self):
        first = capture_session.fingerprint(self.payload)
        self.assertEqual(first, capture_session.fingerprint(dict(self.payload)))
        changed = dict(self.payload, summary="Different session summary")
        self.assertNotEqual(first, capture_session.fingerprint(changed))

    def test_append_is_idempotent(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            target, created = capture_session.append_entry(root, self.payload, now=self.now)
            self.assertTrue(created)
            target_again, created_again = capture_session.append_entry(root, self.payload, now=self.now)
            self.assertEqual(target, target_again)
            self.assertFalse(created_again)
            text = target.read_text(encoding="utf-8")
            self.assertEqual(text.count("<!-- myme-session:"), 1)

    def test_cli_dry_run_does_not_write(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            input_file = root / "session.json"
            input_file.write_text(json.dumps({"summary": "dry run"}), encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(MODULE), str(input_file), "--root", str(root), "--dry-run"],
                check=False, capture_output=True, text=True,
            )
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertIn("dry run", result.stdout)
            self.assertFalse((root / "journal").exists())


if __name__ == "__main__":
    unittest.main()
