"""Retry a PR run only when every unsuccessful job missed a hosted Mac."""

from collections import Counter
import json
import os
from pathlib import Path
import subprocess
from urllib.parse import urlencode


WORKFLOW = ".github/workflows/pull-request.yml"
MAX_RETRIES = 2
NO_RUNNER = "The job was not acquired by Runner of type hosted even after multiple attempts"
CAPACITY = "Due to capacity constraints, jobs targeting macOS arm64 runners may experience longer queue times."


def pages(path, key=None):
    query = f".{key or ''}[] | @json"
    output = subprocess.check_output(["gh", "api", "--paginate", path, "--jq", query], text=True)
    return [json.loads(line) for line in output.splitlines()]


def missed_mac(root, job):
    if not (
        job["status"] == "completed" and job["conclusion"] == "cancelled"
        and job["labels"] == ["macos-15"] and job["steps"] == []
        and job["runner_id"] == 0 and not job["runner_name"]
    ):
        return False
    annotations = pages(f'{root}/check-runs/{job["id"]}/annotations?per_page=100')
    messages = {(a["annotation_level"], a["message"]) for a in annotations if a["path"] == ".github"}
    return {("failure", NO_RUNNER), ("notice", CAPACITY)} <= messages


def current_pr(root, run):
    # Fork workflow_run events can have an empty pull_requests array.
    repo = run["head_repository"]
    if not repo:
        return False
    params = urlencode({"state": "open", "base": "main", "head": f'{repo["owner"]["login"]}:{run["head_branch"]}'})
    pulls = pages(f"{root}/pulls?{params}")
    if not any(
        p["head"]["sha"] == run["head_sha"] and p["head"]["ref"] == run["head_branch"]
        and (p["head"]["repo"] or {}).get("id") == repo["id"]
        for p in pulls
    ):
        return False
    # A label can start a newer run for the very same commit. Check the
    # attempt as well, in case a maintainer already clicked Re-run.
    query = urlencode({"event": "pull_request", "head_sha": run["head_sha"], "per_page": 100})
    url = f"{root}/actions/workflows/pull-request.yml/runs?{query}"
    runs = pages(url, "workflow_runs")
    latest = next((r for r in runs if r["head_branch"] == run["head_branch"]
                   and (r["head_repository"] or {}).get("id") == repo["id"]), None)
    return bool(latest) and all(latest[key] == run[key] for key in (
        "id", "run_attempt", "status", "conclusion", "head_sha", "head_branch",
    ))


def covers_prior_failures(api, attempt, jobs):
    # A partial manual rerun can omit a failure that rerun-failed-jobs
    # would pick up. Require a current result for each such job name,
    # including all siblings when the matrix uses duplicate display names.
    if attempt == 1:
        return True
    current = Counter(j["name"] for j in jobs)
    for earlier in range(1, attempt):
        prior = pages(f"{api}/attempts/{earlier}/jobs?per_page=100", "jobs")
        counts = Counter(j["name"] for j in prior)
        if not prior or any(
            j["conclusion"] not in ("success", "skipped") and current[j["name"]] < counts[j["name"]]
            for j in prior
        ):
            return False
    return True


def inspect_run(root, run, *, dry_run=False):
    if run["event"] != "pull_request" or run["path"] != WORKFLOW or run["status"] != "completed":
        return "Outside the PR test workflow."
    attempt = run["run_attempt"]
    api = f'{root}/actions/runs/{run["id"]}'
    jobs = pages(f"{api}/attempts/{attempt}/jobs?per_page=100", "jobs")
    counts = Counter(job["conclusion"] or job["status"] for job in jobs)
    print(f'### [PR tests #{run["run_number"]}, attempt {attempt}]({run["html_url"]}/attempts/{attempt})')
    print()
    print(", ".join(f"{count} {result}" for result, count in sorted(counts.items())) or "No jobs.")
    print()
    if run["conclusion"] != "failure":
        return "No retry needed." if run["conclusion"] == "success" else "Run is ineligible for retry."
    if attempt > MAX_RETRIES:
        return "Retry limit reached."
    failed = [j for j in jobs if j["conclusion"] not in ("success", "skipped")]
    # One API call retries several unassigned jobs together. Never include
    # a real test failure, a manual cancellation or a job that started.
    if not failed or not all(missed_mac(root, j) for j in failed):
        return "No retry. Could not attribute all failures to macOS runner capacity."
    if not covers_prior_failures(api, attempt, jobs):
        return "No retry. An earlier failure is missing from this attempt."
    if not current_pr(root, run):
        return "No retry. PR closed, head changed or run superseded."
    if dry_run:
        return f"Would retry {len(failed)} unstarted macOS job(s)."
    subprocess.run(["gh", "api", "--method", "POST", "--silent", f"{api}/rerun-failed-jobs"], check=True)
    return f"Requested retry of {len(failed)} unstarted macOS job(s)."


if __name__ == "__main__":
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    print(inspect_run(f'repos/{os.environ["GITHUB_REPOSITORY"]}', event["workflow_run"]))
