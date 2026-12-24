import json
import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci import wait_windows_rpc as rpc

NAME = "windows / Linux RPC inputs (nova5)"


@pytest.mark.parametrize("result", ["failure", "timed_out", "cancelled", "skipped"])
def test_failed_producer_never_allows_download(result):
    with pytest.raises(RuntimeError, match=result):
        rpc.producer_ready([dict(name=NAME, status="completed", conclusion=result)])


@pytest.mark.parametrize("name", [NAME, "Linux RPC inputs (nova5)"])
def test_only_successful_nova5_is_accepted(name):
    assert not rpc.producer_ready([])
    assert not rpc.producer_ready([dict(name=name.replace("nova5", "fr5"), status="completed", conclusion="success")])
    assert not rpc.producer_ready([dict(name=name, status="in_progress")])
    job = dict(name=name, status="completed", conclusion="success")
    assert rpc.producer_ready([job])
    with pytest.raises(RuntimeError, match="Multiple"):
        rpc.producer_ready([job, job])


def test_wait_checks_current_run_and_attempt(monkeypatch):
    for key, value in dict(GITHUB_RUN_ID="88", GITHUB_RUN_ATTEMPT="2", GITHUB_REPOSITORY="a/b").items():
        monkeypatch.setenv(key, value)
    calls = []

    def request(args, **kwargs):
        calls.append(args)
        if len(calls) == 1:
            raise subprocess.CalledProcessError(1, args)
        return json.dumps([{"jobs": []}, {"jobs": [dict(name=NAME, status="completed", conclusion="success")]}])

    monkeypatch.setattr(subprocess, "check_output", request)
    monkeypatch.setattr(rpc.time, "sleep", lambda seconds: None)
    rpc.wait()
    assert len(calls) == 2
    assert calls[0][-1] == "repos/a/b/actions/runs/88/attempts/2/jobs?per_page=100"
    with pytest.raises(TimeoutError):
        rpc.wait(0)
