from pathlib import Path

import pytest
import yaml


def workflow(name):
    path = Path(__file__).resolve().parents[2] / ".github/workflows" / f"{name}.yml"
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


def test_windows_waits_only_at_the_rpc_boundary():
    parent = workflow("windows")["jobs"]
    producer = parent["rpc-inputs"]
    assert producer["name"] == "Linux RPC inputs (nova5)"
    assert producer["if"] == parent["shared"]["if"]
    assert "strategy" not in producer and "needs" not in producer
    arm = parent["arm"]
    assert "needs" not in arm
    assert arm["with"]["robot"] == "${{ matrix.robot }}"
    jobs = workflow("windows-arm")["jobs"]
    assert "rpc-inputs" not in jobs
    assert "needs" not in jobs["windows"]
    steps = jobs["windows"]["steps"]
    wait = next(i for i, s in enumerate(steps) if "wait_windows_rpc.py" in s.get("run", ""))
    assert any("test.ps1" in s.get("run", "") and "--smoke" in s["run"] for s in steps[:wait])
    assert steps[wait]["if"] == steps[wait + 1]["if"] == "inputs.robot == 'nova5'"
    assert steps[wait + 1]["with"]["run-id"] == "${{ github.run_id }}"
    assert steps[wait + 1]["with"]["name"] == producer["steps"][-1]["with"]["name"]


@pytest.mark.parametrize("suite", ["windows-arm", "standalone", "ros2", "docker-only"])
def test_schedule_starts_cold_and_cache_keys_survive_new_commits(suite):
    if suite == "windows-arm":
        path = Path(__file__).resolve().parents[2] / ".github/actions/windows-setup/action.yml"
        steps = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["runs"]["steps"]
    else:
        steps = [step for job in workflow(suite)["jobs"].values() for step in job["steps"]]
    caches = [
        step for step in steps
        if step.get("uses", "").startswith("actions/cache")
    ]
    restores = [s for s in caches if "/save@" not in s["uses"]]
    assert len(restores) == 1
    assert any(expr in restores[0]["if"] for expr in (
        "github.event_name != 'schedule'", "github.event_name == 'pull_request'",
    ))
    assert "github.sha" not in restores[0]["with"]["key"]
    if suite != "windows-arm":
        assert "hashFiles('hakoniwa-robot-arm/versions/standalone.json')" in restores[0]["with"]["key"]
    assert any("/save@" in s["uses"] and s["with"]["path"] == restores[0]["with"]["path"] for s in caches)


def test_windows_shared_build_is_independent_and_selected_with_nova5():
    shared = workflow("windows")["jobs"]["shared"]
    native = workflow("windows-arm")["jobs"]["windows"]
    assert "needs" not in shared
    assert shared["if"] == "inputs.robots == '' || contains(fromJSON(inputs.robots || '[]'), 'nova5')"
    for job in (native, shared):
        assert any(step.get("uses") == "./.github/actions/windows-setup" for step in job["steps"])
    assert any("--shared-root" in step.get("run", "") for step in shared["steps"])
    assert all("--shared-root" not in step.get("run", "") for step in native["steps"])
