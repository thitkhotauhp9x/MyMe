import importlib.util
import os
import tempfile
import unittest
from pathlib import Path

MODULE = Path(__file__).parents[1] / "scripts" / "record_event.py"
SPEC = importlib.util.spec_from_file_location("record_event", MODULE)
record_event = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(record_event)


class RecordEventTests(unittest.TestCase):
    def test_clean_removes_newlines_and_limits_length(self):
        self.assertEqual(record_event.clean(" a\n b "), "a b")
        self.assertEqual(len(record_event.clean("x" * 600)), 500)

    def test_clean_redacts_common_credentials(self):
        self.assertEqual(
            record_event.clean("api_key=abc123 ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456"),
            "api_key=[REDACTED] [REDACTED]",
        )

    def test_append_entry_is_idempotent_for_same_run(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.md"
            entry = ["", "<!-- myme-event:123 -->", "## Event"]
            self.assertTrue(record_event.append_entry(path, entry, "<!-- myme-event:123 -->"))
            self.assertFalse(record_event.append_entry(path, entry, "<!-- myme-event:123 -->"))
            rendered = path.read_text(encoding="utf-8")
            self.assertEqual(rendered.count("myme-event:123"), 1)
            self.assertIn("\n## Event\n", rendered)

    def test_append_entry_without_marker_always_appends(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "journal.md"
            entry = ["## Event"]
            self.assertTrue(record_event.append_entry(path, entry))
            self.assertTrue(record_event.append_entry(path, entry))
            self.assertEqual(path.read_text(encoding="utf-8").count("## Event"), 2)

    def test_push_description_does_not_include_commit_messages(self):
        old_name = record_event.EVENT_NAME
        old_action = record_event.EVENT_ACTION
        try:
            record_event.EVENT_NAME = "push"
            record_event.EVENT_ACTION = ""
            title, details = record_event.describe({
                "ref": "refs/heads/main",
                "commits": [{"message": "SHOULD NOT BE LOGGED"}],
                "after": "abc123",
            })
            rendered = "\n".join([title, *details])
            self.assertIn("Commit count", rendered)
            self.assertNotIn("SHOULD NOT BE LOGGED", rendered)
        finally:
            record_event.EVENT_NAME = old_name
            record_event.EVENT_ACTION = old_action


if __name__ == "__main__":
    unittest.main()
