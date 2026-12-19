import json
from pathlib import Path
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from ci import update_assets as assets


def test_all_groups_covered_and_noop(monkeypatch, tmp_path):
    monkeypatch.chdir(ROOT)
    workflow = yaml.safe_load((ROOT / ".github/workflows/update-assets.yml").read_text())
    groups = workflow["jobs"]["propose"]["strategy"]["matrix"]["group"]
    assert set(groups) == set(assets.GROUPS)
    pins = {(repo, branch): old for group in groups for repo, branch, old, _ in assets.pins(group)}
    assert pins["Dobot-Arm/DOBOT_6Axis_ROS2_V4", "jazzy"]
    assert pins["Dobot-Arm/DOBOT_6Axis_ROS2_V4", "main"]
    monkeypatch.setattr(assets, "head", lambda repo, branch: pins[repo, branch])
    body = tmp_path / "body.md"
    for group in groups:
        monkeypatch.setattr(sys, "argv", ["update_assets", group, "--write", str(body)])
        assets.main()
        assert not body.exists()


def test_model_and_license_are_updated_together(monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(assets, "head", lambda *_: "a" * 40)
    assert assets.plan("model-fr5") == ({}, [])
    files, changes = assets.plan("model-so101")
    assert {p.name for p in files} == {"source.yaml", "LICENSE_INFO.yaml"}
    assert all("a" * 40 in text for text in files.values())
    assert len(changes) == 1 and "/compare/" in changes[0]


def test_simulation_uses_candidate_revision(monkeypatch):
    monkeypatch.chdir(ROOT)
    new = "b" * 40
    repo = "hakoniwalab/hakoniwa-mujoco-robots"
    monkeypatch.setattr(assets, "head", lambda *_: new)
    monkeypatch.setattr(assets, "HOLDS", {"hakoniwalab/hakoniwa-mbody-registry": "hold"})

    def version(name, sha):
        assert (name, sha) == (repo, new)
        return "99.1.2"

    monkeypatch.setattr(assets, "mujoco_version", version)
    files, changes = assets.plan("simulation")
    assert len(files) == len(changes) == 3
    assert json.loads(files[assets.STANDALONE])["recipe"]["hakoniwa-mujoco-robots"] == new
    for robot in ("fr5", "nova5"):
        assert "mujoco==99.1.2" in files[Path(f"recipes/{robot}/model-forge-requirements.txt")]

    monkeypatch.setattr(assets, "mujoco_version", lambda *_: "99.1.2\nother")
    with pytest.raises(ValueError):
        assets.plan("simulation")


def test_reject_non_sha(monkeypatch):
    monkeypatch.chdir(ROOT)
    monkeypatch.setattr(assets, "head", lambda *_: "main")
    with pytest.raises(ValueError):
        assets.plan("runtime")


def test_foundation_update_keeps_all_arm_recipes_in_sync(monkeypatch):
    monkeypatch.chdir(ROOT)
    old = json.loads(assets.STANDALONE.read_text())["foundation"]
    target = "hakoniwa-pdu-endpoint"
    new = "d" * 40
    monkeypatch.setattr(assets, "head", lambda *_: new)
    monkeypatch.setattr(assets, "HOLDS", {
        repo: "test" for repo, *_ in assets.pins("foundation") if repo != f"hakoniwalab/{target}"
    })
    files, changes = assets.plan("foundation")
    assert len(changes) == 1 and len(files) == 4
    expected = {**old, target: new}
    assert json.loads(files.pop(assets.STANDALONE))["foundation"] == expected
    for content in files.values():
        requirements = yaml.safe_load(content)["foundation_requirements"]
        assert {k: v["source"]["revision"] for k, v in requirements.items()} == expected
