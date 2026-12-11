#!/usr/bin/env python3
"""Reuse successful runs of this workflow for the checked-out release commit."""

import json
import os
from pathlib import Path
import subprocess
import time


def select_run(runs, sha, current_id):
    return next((run for run in runs
                 if run["head_sha"] == sha
                 and run["id"] != current_id
                 and run["status"] == "completed"
                 and run["conclusion"] == "success"), None)


def main():
    sha = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    current_id = int(os.environ["GITHUB_RUN_ID"])
    repo = os.environ["GITHUB_REPOSITORY"]
    endpoint = f"repos/{repo}/actions/workflows/release.yml/runs?head_sha={sha}&per_page=100"
    reused = None
    try:
        for attempt in range(7):
            pages = json.loads(subprocess.check_output(
                ["gh", "api", "--paginate", "--slurp", endpoint], text=True, timeout=30,
            ))
            runs = [run for page in pages for run in page["workflow_runs"]]
            reused = select_run(runs, sha, current_id)
            if reused:
                print(f"Reuse successful checks for {sha}: {reused['html_url']}")
                break
            # Only wait for earlier runs to avoid concurrent release runs
            # waiting on each other. After 60 seconds, run our own tests.
            pending = any(run["head_sha"] == sha and run["id"] < current_id
                          and run["status"] != "completed" for run in runs)
            if not pending or attempt == 6:
                break
            print("Waiting for an earlier run of the same commit...", flush=True)
            time.sleep(10)
    except (subprocess.SubprocessError, ValueError, KeyError) as error:
        print(f"Unable to reuse checks; running tests locally: {error}")
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        output.write(f"reused={'true' if reused else 'false'}\n")
    if reused:
        with Path(os.environ["GITHUB_STEP_SUMMARY"]).open("a") as summary:
            summary.write(f"Tests reused for `{sha}`: {reused['html_url']}\n")


if __name__ == "__main__":
    main()
