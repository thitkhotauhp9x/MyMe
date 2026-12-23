from pathlib import Path
import unittest


WORKFLOW = (
    Path(__file__).parents[1]
    / ".github"
    / "workflows"
    / "journal-events.yml"
)


class WorkflowConfigTests(unittest.TestCase):
    def setUp(self):
        self.content = WORKFLOW.read_text(encoding="utf-8")

    def test_fork_pull_requests_skip_journal_write(self):
        self.assertIn(
            "if: github.event_name != 'pull_request' || "
            "github.event.pull_request.head.repo.full_name == github.repository",
            self.content,
        )

    def test_workflow_does_not_use_pull_request_target(self):
        self.assertNotIn("pull_request_target:", self.content)

    def test_workflow_does_not_register_unhandled_workflow_run_event(self):
        self.assertNotIn("workflow_run:", self.content)

    def test_actions_use_node24_compatible_major_versions(self):
        self.assertIn("uses: actions/checkout@v7", self.content)
        self.assertIn("uses: actions/setup-python@v7", self.content)
        self.assertNotIn("uses: actions/checkout@v4", self.content)
        self.assertNotIn("uses: actions/setup-python@v5", self.content)


if __name__ == "__main__":
    unittest.main()
