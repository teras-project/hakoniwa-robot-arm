"""Exercise the PR summary against GitHub API fixtures, including fork runs."""

import json
from pathlib import Path
import sys
from urllib.parse import parse_qs, urlparse

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci import retry_macos as retry


ROOT = "repos/org/arm"
RUN = f"{ROOT}/actions/runs/123"
CHECK = f"https://example.org/api/v3/{ROOT}/check-runs/987"


@pytest.fixture
def data(monkeypatch):
    monkeypatch.setenv("GITHUB_API_URL", "https://example.org/api/v3")
    run = dict(id=123, run_number=76, run_attempt=1, event="pull_request", path=retry.WORKFLOW,
               status="completed", conclusion="failure", head_sha="abc", html_url="https://github.com/org/arm/actions/runs/123",
               head_branch="ci/a+b", head_repository=dict(id=12, owner=dict(login="fork")), pull_requests=[])
    job = dict(id=84, status="completed", conclusion="cancelled", labels=["macos-15"],
               steps=[], runner_id=0, runner_name="", check_run_url=CHECK)
    notices = [
        dict(path=".github", annotation_level="failure", message=retry.NO_RUNNER),
        dict(path=".github", annotation_level="notice", message=retry.CAPACITY),
    ]
    head = dict(repo=dict(id=12), ref="ci/a+b", sha="abc")
    job["name"] = "Mac"
    state = dict(run=run, jobs=[job], prior=[job], notices=notices, head=head, latest=[run.copy()], requests=[])

    state["active"] = []
    state["pulls"] = [dict(number=5, base=dict(ref="main"), head=head)]

    def get(args, text):
        assert args[:2] == ["gh", "api"] and text
        path = args[2] if args[2] != "--paginate" else args[3]
        if path == f"{RUN}/attempts/{run['run_attempt']}/jobs?per_page=100":
            items = state["jobs"]
        elif path == f"{CHECK}/annotations?per_page=100":
            items = notices
        elif path.startswith(f"{ROOT}/pulls?"):
            assert parse_qs(urlparse(path).query) == dict(state=["open"], head=["fork:ci/a+b"])
            items = state["pulls"]
        elif path.startswith(f"{ROOT}/actions/workflows/pull-request.yml/runs?event=pull_request&status="):
            status = parse_qs(urlparse(path).query)["status"][0]
            items = [r for r in state["active"] if r["status"] == status]
        elif path == f"{RUN}/attempts/1/jobs?per_page=100":
            items = state["prior"]
        else:
            assert path == f"{ROOT}/actions/workflows/pull-request.yml/runs?event=pull_request&head_sha=abc&per_page=100"
            items = state["latest"]
        return "\n".join(map(json.dumps, items))

    def post(args, check):
        assert check
        state["requests"].append(args)

    monkeypatch.setattr(retry.subprocess, "check_output", get)
    monkeypatch.setattr(retry.subprocess, "run", post)
    return state


@pytest.mark.parametrize("attempt", [1, 2])
def test_groups_unstarted_jobs_once(data, attempt, capsys):
    data["run"]["run_attempt"] = data["latest"][0]["run_attempt"] = attempt
    data["jobs"] += [dict(data["jobs"][0], id=85), dict(name="Linux", conclusion="success"), dict(name="Other", conclusion="skipped")]
    retry.inspect_run(ROOT, data["run"])
    assert "2 cancelled, 1 skipped, 1 success" in capsys.readouterr().out
    assert data["requests"] == [["gh", "api", "--method", "POST", "--silent", f"{RUN}/rerun-failed-jobs"]]


@pytest.mark.parametrize("change", [
    dict(event="push"), dict(path="another.yml"), dict(status="in_progress"), dict(run_attempt=3),
    dict(conclusion="cancelled"), dict(conclusion="action_required"), dict(head_repository=None),
])
def test_other_runs(data, change):
    data["run"].update(change)
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


@pytest.mark.parametrize("change", [
    dict(labels=["ubuntu-24.04"]), dict(labels=["self-hosted", "macos-15"]), dict(steps=[{}]),
    dict(runner_name="Mac"), dict(runner_id=127), dict(conclusion="failure"), dict(conclusion="timed_out"),
    dict(status="queued", conclusion=None),
])
def test_no_retry_for_mixed_failure(data, change):
    data["jobs"].append(dict(data["jobs"][0], id=85, **change))
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


@pytest.mark.parametrize("index", [0, 1])
def test_both_annotations_required(data, index):
    data["notices"].pop(index)
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


@pytest.mark.parametrize("url", [
    None, "", CHECK.replace("example.org", "other.org"), CHECK.replace("org/arm", "org/other"),
    CHECK + "/extra", CHECK + "?query", CHECK.rstrip("987"), CHECK + "abc",
])
def test_invalid_check_url_fails_closed(data, url):
    data["jobs"][0]["check_run_url"] = url
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


@pytest.mark.parametrize("change", [dict(sha="new"), dict(repo=None), dict(repo=dict(id=89)), dict(ref="other")])
def test_pr_updated_or_deleted(data, change):
    data["head"].update(change)
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


@pytest.mark.parametrize("change", [dict(id=124), dict(run_attempt=2), dict(status="in_progress")])
def test_newer_run_or_attempt(data, change):
    data["latest"][0].update(change)
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


def test_other_forks_and_branches_can_share_a_sha(data):
    data["latest"][:0] = [dict(data["run"], id=124, head_branch="other"),
                          dict(data["run"], id=125, head_repository=dict(id=13))]
    retry.inspect_run(ROOT, data["run"])
    assert len(data["requests"]) == 1


def test_same_source_on_other_base_requires_an_exact_pr(data):
    main = dict(number=5, base=dict(ref="main"))
    other = dict(number=8, base=dict(ref="release"))
    data["pulls"].append(dict(other, head=data["head"]))
    data["latest"][0]["pull_requests"] = [main]
    data["latest"].insert(0, dict(data["run"], id=126, pull_requests=[other]))
    for links in ([], [other], [dict(main, number=9)], [main, other]):
        data["run"]["pull_requests"] = links
        retry.inspect_run(ROOT, data["run"])
        assert not data["requests"]
    data["run"]["pull_requests"] = [main]
    retry.inspect_run(ROOT, data["run"])
    assert len(data["requests"]) == 1


def test_active_old_pr_attempt_blocks_retry_even_on_another_sha(data):
    older = dict(data["run"], id=11, head_sha="older", run_attempt=2, status="in_progress")
    for links in ([], [dict(number=5)]):
        data["active"] = [dict(older, pull_requests=links)]
        retry.inspect_run(ROOT, data["run"])
        assert not data["requests"]
    data["active"] = [dict(older, pull_requests=[dict(number=6)]), dict(older, head_branch="other")]
    retry.inspect_run(ROOT, data["run"])
    assert len(data["requests"]) == 1


def test_partial_rerun_must_account_for_previous_failures(data):
    data["run"]["run_attempt"] = data["latest"][0]["run_attempt"] = 2
    data["prior"].append(dict(name="Windows", conclusion="failure"))
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]
    data["jobs"].append(dict(name="Windows", conclusion="success"))
    retry.inspect_run(ROOT, data["run"])
    assert len(data["requests"]) == 1


def test_success_still_summarized(data, capsys):
    data["jobs"] = [dict(conclusion="success")] * 27
    retry.inspect_run(ROOT, dict(data["run"], conclusion="success"))
    assert "27 success" in capsys.readouterr().out
    assert not data["requests"]


def test_empty_jobs_and_dry_run_do_not_retry(data):
    assert "Would retry" in retry.inspect_run(ROOT, data["run"], dry_run=True)
    data["jobs"].clear()
    retry.inspect_run(ROOT, data["run"])
    assert not data["requests"]


def test_privileged_summary_only_uses_default_branch():
    directory = Path(__file__).resolve().parents[2] / ".github/workflows"
    workflow = yaml.load((directory / "pr-test-summary.yml").read_text(), Loader=yaml.BaseLoader)
    parent = yaml.load((directory / "pull-request.yml").read_text(), Loader=yaml.BaseLoader)
    assert workflow["on"] == {"workflow_run": {"workflows": [parent["name"], "Weekly tests"], "types": ["completed"]}}
    job = workflow["jobs"]["summary"]
    assert job["if"] == "github.event.workflow_run.event == 'pull_request'"
    assert "issues" not in job["permissions"]
    checkout, report = job["steps"]
    assert checkout["with"]["ref"] == "${{ github.sha }}"
    assert checkout["with"]["persist-credentials"] == "false"
    assert report["run"] == 'python3 -I tools/ci/retry_macos.py >> "$GITHUB_STEP_SUMMARY"'
