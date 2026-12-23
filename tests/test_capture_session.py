import importlib.util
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
    def test_render_formats_session_summary(self):
        now = datetime(2026, 12, 23, 15, 30, tzinfo=ZoneInfo("Asia/Ho_Chi_Minh"))
        rendered = capture_session.render({
            "title": "MyMe v2",
            "objective": "Add session capture",
            "project": "thitkhotauhp9x/MyMe",
            "actions": ["Added JSON capture CLI"],
            "outcome": ["Unit tests pass"],
            "next_steps": ["Configure authorized handoff"],
        }, now=now)
        self.assertIn("15:30:00", rendered)
        self.assertIn("MyMe v2", rendered)
        self.assertIn("Added JSON capture CLI", rendered)
        self.assertIn("Configure authorized handoff", rendered)

    def test_redacts_common_secrets(self):
        value = capture_session.safe("api_key=abc123 ghp_ABCDEFGHIJKLMNOPQRSTUVWXYZ123456")
        self.assertNotIn("abc123", value)
        self.assertNotIn("ghp_", value)
        self.assertIn("[REDACTED]", value)

    def test_rejects_unknown_fields(self):
        with self.assertRaises(ValueError):
            capture_session.render({"transcript": "entire private conversation"})

    def test_rejects_or_limits_unbounded_text(self):
        self.assertLessEqual(len(capture_session.safe("x" * 5000)), 1200)


if __name__ == "__main__":
    unittest.main()
