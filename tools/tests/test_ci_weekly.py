import json
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci import report_weekly as weekly


@pytest.fixture
def event(monkeypatch):
    data = {
        "repository": {"id": 9, "full_name": "org/repo", "default_branch": "main"},
        "workflow_run": dict(
            event="schedule",
            status="completed",
            conclusion="failure",
            path=".github/workflows/weekly.yml",
            head_repository={"id": 9},
            head_branch="main",
            html_url="https://github.com/org/repo/actions/runs/123",
            id=123,
            workflow_id=1,
            name="Weekly tests",
            run_attempt=1,
            run_number=42,
            run_started_at="2026-12-13T19:17:01Z",
            head_sha="abcd",
        ),
    }

    # This ID belongs to the summary, not the weekly run.
    monkeypatch.setenv("GITHUB_RUN_ID", "999")
    monkeypatch.setenv("GITHUB_API_URL", "https://api.github.com")
    return data


@pytest.fixture
def api(monkeypatch):
    issues = []
    comments = []
    calls = []

    def post(path, **fields):
        calls.append((path, fields))
        item = dict(user={"login": "github-actions[bot]"}, number=5, **fields)
        if path.endswith("/comments"):
            comments.append(item)
        else:
            issues.append(item)

    def items(path, field="."):
        if field == ".jobs":
            return [
                dict(
                    status="completed",
                    conclusion="failure",
                    name=name,
                    html_url="job",
                    steps=[dict(name="Build", conclusion="failure")],
                )
                for name in ("macOS (nova5)", "Ubuntu (fr5)")
            ] + [dict(conclusion="success", name="Windows (so101)")]
        if field == ".artifacts":
            return [dict(id=33, name="diagnostics", expired=False)]
        return comments if "/comments?" in path else issues

    monkeypatch.setattr(weekly, "items", items)
    monkeypatch.setattr(weekly, "post", post)
    return calls, issues


def test_group_failures_deduplicate_and_append(event, api):
    calls, issues = api
    weekly.report(event)
    weekly.report(event)
    assert len(calls) == 1
    path, fields = calls[0]
    assert path == "repos/org/repo/issues"
    body = fields["body"]
    assert all(s in body for s in ("nova5", "fr5", "Build", "abcd", "/runs/123/artifacts/33"))
    assert "so101" not in body

    event["workflow_run"]["id"] += 1
    weekly.report(event)
    weekly.report(event)
    assert len(calls) == 2
    assert calls[1][0] == "repos/org/repo/issues/5/comments"

    event["workflow_run"].update(workflow_id=2, id=125)
    weekly.report(event)
    assert len(issues) == 2


def test_dont_trust_issue_body_from_a_user(event, api):
    calls, issues = api
    issues.append(dict(user={"login": "test"}, body="<!-- weekly-workflow:1 -->"))
    weekly.report(event)
    assert calls[0][0] == "repos/org/repo/issues"


def test_metadata_unavailable(event, api, monkeypatch):
    calls, _ = api
    original = weekly.items

    def items(path, field="."):
        if field == ".jobs":
            raise subprocess.CalledProcessError(1, ["gh"])
        return original(path, field)

    monkeypatch.setattr(weekly, "items", items)
    weekly.report(event)
    assert "/runs/123/attempts/1" in calls[0][1]["body"]


@pytest.mark.parametrize(
    "change",
    [
        dict(event="push"),
        dict(event="pull_request"),
        dict(event="workflow_dispatch"),
        dict(head_branch="other"),
        dict(path=".github/workflows/another.yml"),
        dict(status="in_progress"),
        dict(head_repository={"id": 10}),
        dict(head_repository=None),
        dict(conclusion="cancelled"),
        dict(conclusion="success"),
        dict(conclusion="action_required"),
    ],
)
def test_only_scheduled_failures_on_default_branch(event, api, change):
    event["workflow_run"].update(change)
    weekly.report(event)
    assert not api[0]


def test_every_scheduled_suite_is_reported():
    workflows = Path(__file__).resolve().parents[2] / ".github/workflows"
    configs = [
        yaml.load(path.read_text(), Loader=yaml.BaseLoader) for path in workflows.glob("*.yml")
    ]
    # Share one completion listener. A dedicated issue workflow would add
    # a skipped run to Actions on every successful weekly test.
    listener, = [c for c in configs if "workflow_run" in c["on"]]
    assert listener["on"]["workflow_run"] == {
        "workflows": ["Pull request tests", "Weekly tests"], "types": ["completed"],
    }
    job = listener["jobs"]["weekly"]
    assert "github.event.workflow_run.event == 'schedule'" in job["if"]
    assert "github.event.workflow_run.head_repository.id == github.event.repository.id" in job["if"]
    assert job["permissions"] == {"contents": "read", "actions": "write", "checks": "read", "issues": "write"}
    checkout, report = job["steps"]
    assert checkout["with"]["ref"] == "${{ github.sha }}"
    assert checkout["with"]["persist-credentials"] == "false"
    assert report["run"] == 'python3 -I tools/ci/report_weekly.py >> "$GITHUB_STEP_SUMMARY"'
    parent = next(c for c in configs if c["name"] == "Weekly tests")
    assert "schedule" in parent["on"]
    jobs = parent["jobs"]
    assert set(jobs) == {"standalone", "windows", "ros2", "docker"}
    for name in jobs:
        child = yaml.load((workflows / Path(jobs[name]["uses"]).name).read_text(), Loader=yaml.BaseLoader)
        assert "schedule" not in child["on"]
        assert child["on"]["workflow_call"]["inputs"]["robots"]["required"] == "false"


def test_one_timed_out_job_before_artifacts(event, api, monkeypatch):
    calls, _ = api
    event["workflow_run"]["conclusion"] = "timed_out"

    def items(path, field="."):
        if field == ".jobs":
            return [dict(conclusion="timed_out", name="Windows (fr5)", html_url="job")]
        return []

    monkeypatch.setattr(weekly, "items", items)
    weekly.report(event)
    assert len(calls) == 1
    assert "Windows (fr5)" in calls[0][1]["body"]


@pytest.fixture
def capacity(event, api, monkeypatch):
    run = event["workflow_run"]
    root = "repos/org/repo"
    endpoint = f"{root}/actions/runs/123"
    check = f"https://api.github.com/{root}/check-runs/42"
    state = dict(
        jobs=[dict(id=42, status="completed", conclusion="cancelled", labels=["macos-15"],
                   runner_id=0, runner_name="", steps=[], check_run_url=check,
                   html_url="https://github.com/org/repo/actions/runs/123/job/42", name="macOS")],
        annotations=[dict(path=".github", annotation_level="failure", message=weekly.retry_macos.NO_RUNNER),
                     dict(path=".github", annotation_level="notice", message=weekly.retry_macos.CAPACITY)],
        retries=[], head="abcd", current={}, reject=False, prior=[dict(name="macOS", conclusion="cancelled")],
    )
    original = weekly.items

    def items(path, field="."):
        if field == ".jobs":
            assert path == f"{endpoint}/attempts/{run['run_attempt']}/jobs?per_page=100"
            return state["jobs"]
        return original(path, field)

    def get(args, text):
        assert args[:2] == ["gh", "api"] and text
        if args[2] == "--paginate":
            if args[3] == f"{endpoint}/attempts/1/jobs?per_page=100":
                return "\n".join(map(json.dumps, state["prior"]))
            assert args[3] in (f"{root}/check-runs/42/annotations?per_page=100", f"{check}/annotations?per_page=100")
            return "\n".join(map(json.dumps, state["annotations"]))
        if args[2] == f"{root}/git/ref/heads/main":
            return json.dumps({"object": {"sha": state["head"]}})
        assert args[2] == f"{root}/actions/workflows/1/runs?event=schedule&per_page=1"
        return json.dumps({"workflow_runs": [dict(run, **state["current"])]})

    def retry(args, check):
        assert check and args == ["gh", "api", "--method", "POST", "--silent", f"{endpoint}/rerun-failed-jobs"]
        state["retries"].append(run["run_attempt"])
        if state["reject"]:
            raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(weekly, "items", items)
    monkeypatch.setattr(subprocess, "check_output", get)
    monkeypatch.setattr(subprocess, "run", retry)
    return state


def test_success_after_capacity_retry_does_not_open_issue(event, capacity, api):
    capacity["jobs"].extend([dict(conclusion="success"), dict(conclusion="skipped")])
    weekly.report(event)
    event["workflow_run"].update(run_attempt=2, conclusion="success")
    weekly.report(event)
    assert capacity["retries"] == [1]
    assert not api[0]


def test_capacity_exhaustion_reported_once(event, capacity, api):
    for attempt in (1, 2, 3, 3):
        event["workflow_run"]["run_attempt"] = attempt
        weekly.report(event)
    assert capacity["retries"] == [1, 2]
    assert len(api[0]) == 1
    body = api[0][0][1]["body"]
    assert "ランナー不足" in body and "上限" in body and "/attempts/3" in body and "/job/42" in body


@pytest.mark.parametrize("change", [
    dict(event="workflow_dispatch"), dict(conclusion="cancelled"), dict(conclusion="success"),
    dict(event="pull_request"), dict(head_branch="feature"),
])
def test_ignored_runs_never_retry(event, capacity, api, change):
    event["workflow_run"].update(change)
    weekly.report(event)
    assert not capacity["retries"] and not api[0]


@pytest.mark.parametrize("change", [
    dict(run_attempt=2), dict(status="queued"), dict(conclusion="success"),
])
def test_manual_retry_supersedes_weekly_event(event, capacity, api, change):
    capacity["current"].update(change)
    weekly.report(event)
    assert not capacity["retries"] and not api[0]


def test_outdated_commit_is_reported_without_retry(event, capacity, api):
    capacity["head"] = "newer"
    weekly.report(event)
    assert not capacity["retries"]
    assert "更新済み" in api[0][0][1]["body"]


def test_partial_rerun_cannot_hide_a_failing_job(event, capacity, api):
    event["workflow_run"]["run_attempt"] = 2
    capacity["prior"].append(dict(name="Linux", conclusion="failure"))
    weekly.report(event)
    assert not capacity["retries"]
    assert "前の試行" in api[0][0][1]["body"]


def test_superseded_week_on_same_sha_is_not_retried(event, capacity, api):
    capacity["current"]["id"] = 456
    weekly.report(event)
    assert not capacity["retries"]
    assert "最新の週次実行" in api[0][0][1]["body"]


def test_failed_retry_still_reports(event, capacity, api):
    capacity["reject"] = True
    weekly.report(event)
    assert capacity["retries"] == [1]
    assert "リクエストが失敗" in api[0][0][1]["body"]


@pytest.mark.parametrize("cause", ["mixed", "started", "missing_notice", "timeout"])
def test_other_failures_reported_immediately(event, capacity, api, cause):
    job = capacity["jobs"][0]
    if cause == "mixed":
        capacity["jobs"].append(dict(job, name="Linux", conclusion="failure"))
    elif cause == "started":
        job["steps"].append(dict(name="Compile", conclusion="failure"))
    elif cause == "missing_notice":
        capacity["annotations"].pop()
    else:
        event["workflow_run"]["conclusion"] = "timed_out"
    weekly.report(event)
    assert not capacity["retries"]
    assert len(api[0]) == 1
    assert "ランナー不足" not in api[0][0][1]["body"]
