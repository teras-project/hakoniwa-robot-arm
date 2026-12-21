from pathlib import Path

import pytest
import yaml


def workflow(name):
    path = Path(__file__).resolve().parents[2] / ".github/workflows" / f"{name}.yml"
    return yaml.load(path.read_text(), Loader=yaml.BaseLoader)


def test_windows_arms_wait_only_for_their_own_rpc_inputs():
    arm = workflow("windows")["jobs"]["arm"]
    assert "needs" not in arm
    assert arm["with"]["robot"] == "${{ matrix.robot }}"
    jobs = workflow("windows-arm")["jobs"]
    assert jobs["rpc-inputs"]["if"] == "inputs.robot == 'nova5'"
    assert jobs["windows"]["needs"] == "rpc-inputs"
    assert "inputs.robot != 'nova5'" in jobs["windows"]["if"]


@pytest.mark.parametrize("suite", ["windows-arm", "standalone", "ros2", "docker-only"])
def test_schedule_starts_cold_and_cache_keys_survive_new_commits(suite):
    caches = [
        step for job in workflow(suite)["jobs"].values() for step in job["steps"]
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
