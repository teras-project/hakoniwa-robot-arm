"""Retry unassigned weekly Macs before reporting a scheduled failure."""

import json
import os
import subprocess
import sys
from pathlib import Path

# Isolated Python does not add the script directory to sys.path. Only use
# the trusted tools directory checked out by the completion workflow.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci import retry_macos


def items(path, field="."):
    lines = subprocess.check_output(
        ["gh", "api", "--paginate", path, "--jq", f"{field}[] | @json"], text=True
    )
    return [json.loads(line) for line in lines.splitlines()]


def post(path, **fields):
    subprocess.run(
        ["gh", "api", "--method", "POST", path, "--input", "-", "--silent"],
        input=json.dumps(fields),
        text=True,
        check=True,
    )


def describe(run, api, jobs, reason):
    url = run["html_url"]
    attempt = run["run_attempt"]
    lines = [
        f'[{run["name"]} #{run["run_number"]}]({url}/attempts/{attempt})',
        f'- 開始日時（UTC） {run.get("run_started_at") or run["created_at"]}',
        f'- コミット `{run["head_sha"]}`',
        reason,
        "",
        "### 失敗したジョブ",
    ]
    try:
        failures = []
        for job in jobs:
            if job["conclusion"] not in ("success", "skipped"):
                steps = [
                    s["name"]
                    for s in (job.get("steps") or [])
                    if s["conclusion"] in ("failure", "timed_out")
                ]
                failures.append(
                    f'- [{job["name"]}]({job["html_url"]}) — {", ".join(steps) or job["conclusion"]}'
                )
        lines.extend(failures or ["失敗した工程は上記の実行履歴で確認してください。"])
        artifacts = items(f"{api}/artifacts?per_page=100", ".artifacts")
        if any(not artifact["expired"] for artifact in artifacts):
            lines.append("\n### 診断ファイル")
        for artifact in artifacts:
            if not artifact["expired"]:
                lines.append(f'- [{artifact["name"]}]({url}/artifacts/{artifact["id"]})')
    except subprocess.CalledProcessError:
        lines.append("詳細の取得に失敗しました。上記の実行履歴を確認してください。")
    return "\n".join(lines)


def authored_by_bot(item):
    return (item.get("user") or {}).get("login") == "github-actions[bot]"


def retry_or_explain(root, run, api, jobs):
    """Return an Issue note, or None if a newer attempt will handle the result."""
    failed = [j for j in jobs if j["conclusion"] not in ("success", "skipped")]
    if run["conclusion"] != "failure" or not failed:
        return ""
    if not all(retry_macos.missed_mac(root, job) for job in failed):
        return ""
    capacity = "macOS arm64 ランナー不足のため、対象ジョブは開始されませんでした。"
    if run["run_attempt"] > retry_macos.MAX_RETRIES:
        return capacity + " 再試行の上限に達しました。"
    if not retry_macos.covers_prior_failures(api, run["run_attempt"], jobs):
        return "前の試行で失敗したジョブの結果が不足しているため、再試行しません。"
    ref = f'{root}/git/ref/heads/{run["head_branch"]}'
    head = json.loads(subprocess.check_output(["gh", "api", ref], text=True))
    if head["object"]["sha"] != run["head_sha"]:
        return capacity + " 既定ブランチが更新済みのため再試行しません。"
    # Ignore superseded schedules, even when the branch has not advanced.
    path = f'{root}/actions/workflows/{run["workflow_id"]}/runs?event=schedule&per_page=1'
    latest = json.loads(subprocess.check_output(["gh", "api", path], text=True))["workflow_runs"]
    if not latest or latest[0]["id"] != run["id"]:
        return capacity + " 最新の週次実行を確認できないため再試行しません。"
    if any(latest[0][key] != run[key] for key in ("run_attempt", "status", "conclusion", "head_sha")):
        print("A newer attempt supersedes this result.")
        return None
    try:
        subprocess.run(["gh", "api", "--method", "POST", "--silent", f"{api}/rerun-failed-jobs"], check=True)
    except subprocess.CalledProcessError:
        return capacity + " 自動再試行のリクエストが失敗しました。"
    print(f"Requested a retry of {len(failed)} unstarted macOS job(s).")
    return None


def report(event):
    repo = event["repository"]
    run = event["workflow_run"]
    if (run["path"] != ".github/workflows/weekly.yml" or run["status"] != "completed"
            or (run["head_repository"] or {}).get("id") != repo["id"]):
        return
    print(f'### [{run["name"]} #{run["run_number"]}]({run["html_url"]}/attempts/{run["run_attempt"]})')
    print(f'Attempt {run["run_attempt"]} · {run["conclusion"]}')
    if (run["event"] != "schedule" or run["head_branch"] != repo["default_branch"]
            or run["conclusion"] not in ("failure", "timed_out", "startup_failure")):
        return
    root = "repos/" + repo["full_name"]
    api = f'{root}/actions/runs/{run["id"]}'
    jobs = []
    try:
        jobs = items(f'{api}/attempts/{run["run_attempt"]}/jobs?per_page=100', ".jobs")
        reason = retry_or_explain(root, run, api, jobs)
    except (subprocess.CalledProcessError, KeyError, TypeError, ValueError):
        # A metadata outage must not suppress an otherwise reportable failure.
        reason = "再試行の判定に必要な情報を取得できませんでした。実行履歴を確認してください。"
    if reason is None:
        return
    if reason:
        print(reason)
    issues = f"{root}/issues"
    key = f'<!-- weekly-workflow:{run["workflow_id"]} -->'
    marker = f'<!-- weekly-run:{run["id"]} -->'
    issue = next(
        (
            item
            for item in items(f"{issues}?state=open&per_page=100")
            if "pull_request" not in item and authored_by_bot(item) and key in (item["body"] or "")
        ),
        None,
    )
    if issue:
        comments = f'{issues}/{issue["number"]}/comments'
        if marker in issue["body"] or any(
            authored_by_bot(c) and marker in (c["body"] or "")
            for c in items(f"{comments}?per_page=100")
        ):
            print("Already reported this run.")
            return
    body = marker + "\n" + describe(run, api, jobs, reason)
    if issue:
        post(comments, body=body)
    else:
        post(issues, title=f'[CI] {run["name"]} の週次テストが失敗', body=key + "\n" + body)


if __name__ == "__main__":
    report(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
