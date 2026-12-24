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
        "repository": {"full_name": "org/repo", "default_branch": "main"},
        "workflow_run": dict(
            event="schedule",
            conclusion=None,
            head_branch="main",
            html_url="https://github.com/org/repo/actions/runs/123",
            id=123,
            workflow_id=1,
            name="Standalone arms",
            run_attempt=1,
            run_number=42,
            run_started_at="2026-12-13T19:17:01Z",
            head_sha="abcd",
        ),
    }

    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setattr(subprocess, "check_output", lambda *a, **kw: json.dumps(data["workflow_run"]))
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
    # The only completion listener is for PR tests. Weekly runs must never
    # trigger a separate report workflow, even when their checks fail.
    listeners = [c["on"]["workflow_run"] for c in configs if "workflow_run" in c["on"]]
    assert listeners == [{"workflows": ["Pull request tests"], "types": ["completed"]}]
    parent = next(c for c in configs if c["name"] == "Weekly tests")
    assert "schedule" in parent["on"]
    jobs = parent["jobs"]
    assert set(jobs["report"]["needs"]) == {"standalone", "windows", "ros2", "docker"}
    assert "failure() && !cancelled()" in jobs["report"]["if"]
    assert "github.event_name == 'schedule'" in jobs["report"]["if"]
    for name in jobs["report"]["needs"]:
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
