"""Check release test reuse without contacting GitHub."""

import importlib.util
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch


spec = importlib.util.spec_from_file_location(
    "reuse_tests", Path(__file__).resolve().parents[1] / "scripts/reuse_tests.py",
)
reuse = importlib.util.module_from_spec(spec)
spec.loader.exec_module(reuse)


def run_record(run_id=1, sha="abc", status="completed", conclusion="success"):
    return dict(id=run_id, head_sha=sha, status=status, conclusion=conclusion,
                html_url=f"https://github.com/example/repo/actions/runs/{run_id}")


class ReuseTests(unittest.TestCase):
    def test_only_successful_other_runs_of_exact_commit_are_reused(self):
        rejected = [run_record(sha="different"), run_record(run_id=2),
                    run_record(conclusion="failure"), run_record(conclusion="cancelled"),
                    run_record(status="in_progress", conclusion=None)]
        self.assertIsNone(reuse.select_run(rejected, "abc", 2))
        valid = run_record()
        self.assertEqual(reuse.select_run(rejected + [valid], "abc", 2), valid)

    def exercise(self, responses):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "output"
            summary = Path(directory) / "summary"
            with patch.dict(os.environ, {
                "GITHUB_RUN_ID": "2", "GITHUB_REPOSITORY": "example/repo",
                "GITHUB_OUTPUT": str(output), "GITHUB_STEP_SUMMARY": str(summary),
            }), patch.object(reuse.subprocess, "check_output", side_effect=["abc\n", *responses]), \
                    patch.object(reuse.time, "sleep") as sleep:
                reuse.main()
            return output.read_text(), summary.read_text() if summary.exists() else "", sleep.call_count

    def test_waits_for_earlier_run_and_records_source(self):
        pending = json.dumps([{"workflow_runs": [run_record(status="in_progress", conclusion=None)]}])
        success = json.dumps([{"workflow_runs": [run_record()]}])
        output, summary, waits = self.exercise([pending, success])
        self.assertEqual(output, "reused=true\n")
        self.assertIn("actions/runs/1", summary)
        self.assertEqual(waits, 1)

    def test_missing_records_or_api_failure_run_full_tests(self):
        for response in (json.dumps([{"workflow_runs": []}]), subprocess.CalledProcessError(1, "gh")):
            with self.subTest(response=response):
                output, summary, waits = self.exercise([response])
                self.assertEqual(output, "reused=false\n")
                self.assertEqual(summary, "")
                self.assertEqual(waits, 0)

    def test_timeout_runs_full_tests(self):
        pending = json.dumps([{"workflow_runs": [run_record(status="in_progress", conclusion=None)]}])
        output, _, waits = self.exercise([pending] * 7)
        self.assertEqual(output, "reused=false\n")
        self.assertEqual(waits, 6)


if __name__ == "__main__":
    unittest.main()
