"""Record one report per failed scheduled run using trusted GitHub API metadata."""

import json
import os
import subprocess
from pathlib import Path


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


def describe(run, api):
    url = run["html_url"]
    attempt = run["run_attempt"]
    lines = [
        f'[{run["name"]} #{run["run_number"]}]({url}/attempts/{attempt})',
        f'- 開始日時（UTC） {run["run_started_at"]}',
        f'- コミット `{run["head_sha"]}`',
        "",
        "### 失敗したジョブ",
    ]
    try:
        jobs = items(f"{api}/attempts/{attempt}/jobs?per_page=100", ".jobs")
        failures = []
        for job in jobs:
            if job["conclusion"] in ("failure", "timed_out", "startup_failure", "action_required"):
                steps = [
                    s["name"]
                    for s in (job.get("steps") or [])
                    if s["conclusion"] in ("failure", "timed_out")
                ]
                failures.append(
                    f'- [{job["name"]}]({job["html_url"]}) — {", ".join(steps) or "工程不明"}'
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


def report(event):
    root = "repos/" + event["repository"]["full_name"]
    api = f'{root}/actions/runs/{os.environ["GITHUB_RUN_ID"]}'
    # The parent is still running. The job condition checks the failed dependencies.
    run = json.loads(subprocess.check_output(["gh", "api", api], text=True))
    if run["event"] != "schedule" or run["head_branch"] != event["repository"]["default_branch"]:
        return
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
    body = marker + "\n" + describe(run, api)
    if issue:
        post(comments, body=body)
    else:
        post(issues, title=f'[CI] {run["name"]} の週次テストが失敗', body=key + "\n" + body)


if __name__ == "__main__":
    report(json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text()))
