import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "skills/decision-followthrough/scripts/followthrough.py"


def invoke(*paths, as_of="2026-04-14"):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *map(str, paths), "--as-of", as_of, "--format", "json"],
        cwd=ROOT, capture_output=True, text=True, check=False,
    )


class FollowthroughTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.tmp = Path(temp.name)

    def notes(self, name, text):
        path = self.tmp / name
        path.write_text(text, encoding="utf-8")
        return path

    def test_documented_example_reports_cross_file_evidence(self):
        result = invoke("examples/operations.md", "examples/followup.md")
        self.assertEqual(result.returncode, 1)
        report = json.loads(result.stdout)
        self.assertEqual(report["summary"], {"files": 2, "tasks": 7, "open": 5, "closed": 2, "findings": 4})
        self.assertEqual([item["code"] for item in report["findings"]],
                         ["missing-owner", "missing-due", "overdue", "duplicate-task"])
        matches = report["findings"][-1]["occurrences"]
        self.assertEqual([(Path(item["file"]).name, item["line"], item["done"]) for item in matches],
                         [("operations.md", 5, False), ("followup.md", 3, True)])

    def test_markdown_examples_in_fences_and_comments_are_ignored(self):
        path = self.notes("notes.md",
                          "~~~md\n- [ ] fenced\n~~~\n<!--\n- [ ] draft\n-->\n"
                          "> - [ ] quoted\n"
                          "- [ ] actual | owner=@a | due=2026-04-14 <!-- approver recorded -->\n")
        result = invoke(path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["summary"]["tasks"], 1)
        self.assertEqual(json.loads(result.stdout)["tasks"][0]["line"], 8)

    def test_review_date_is_explicit_and_due_today_passes(self):
        path = self.notes("notes.md", "+ [ ] Send | owner=@a | due=2026-04-14\n")
        self.assertEqual(invoke(path).returncode, 0)
        report = json.loads(invoke(path, as_of="2026-04-15").stdout)
        self.assertEqual(report["as_of"], "2026-04-15")
        self.assertEqual(report["findings"][0]["days"], 1)

    def test_invalid_date_and_placeholder_assignment_get_actionable_codes(self):
        path = self.notes("notes.md", "- [ ] Send | owner=TBD | due=2026-02-30 | due=2026-03-10\n")
        result = invoke(path)
        self.assertEqual(result.returncode, 1)
        self.assertEqual([row["code"] for row in json.loads(result.stdout)["findings"]],
                         ["invalid-metadata", "invalid-due", "missing-owner"])

    def test_duplicate_title_normalizes_width_case_and_spacing(self):
        path = self.notes("notes.md", "- [ ] Ａlign  report | owner=a | due=2026-04-16\n"
                          "- [ ] align report | owner=b | due=2026-04-16\n"
                          "- [ ] align report | owner=c | due=2026-04-16 | id=third\n")
        result = invoke(path)
        self.assertEqual(result.returncode, 1)
        finding = json.loads(result.stdout)["findings"][0]
        self.assertEqual(finding["matched_by"], "title")
        self.assertEqual([row["line"] for row in finding["occurrences"]], [1, 2])

    def test_closed_actions_can_omit_fields(self):
        path = self.notes("notes.md", "- [X] Saved handoff\n- [x] Saved handoff\n")
        result = invoke(path)
        self.assertEqual(result.returncode, 0)
        self.assertEqual(json.loads(result.stdout)["summary"]["closed"], 2)

    def test_titleless_checkbox_with_metadata_is_reported(self):
        path = self.notes("notes.md", "- [ ] | owner=@a | due=2026-04-14\n")
        result = invoke(path)
        self.assertEqual(result.returncode, 1)
        self.assertEqual([row["code"] for row in json.loads(result.stdout)["findings"]], ["missing-title"])

    def test_empty_scope_duplicate_path_and_bad_date_are_input_errors(self):
        path = self.notes("notes.md", "# Nothing in scope\n")
        for result, diagnostic in ((invoke(path), "No supported action"),
                                   (invoke(path, path), "each input file once"),
                                   (invoke(path, as_of="20260414"), "YYYY-MM-DD")):
            self.assertEqual(result.returncode, 2)
            self.assertIn(diagnostic, result.stderr)
            self.assertEqual(result.stdout, "")


if __name__ == "__main__":
    unittest.main()
