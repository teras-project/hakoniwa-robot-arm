import json
from pathlib import Path
import sys

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from ci import update_assets as assets
from ci import verify_foundation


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
        assert "mujoco-core==99.1.2" in files[Path(f"recipes/{robot}/model-forge-requirements.txt")]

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
    assert len(changes) == 1 and len(files) == 5
    expected = {**old, target: new}
    assert json.loads(files.pop(assets.STANDALONE))["foundation"] == expected
    for content in files.values():
        requirements = yaml.safe_load(content)["foundation_requirements"]
        assert {k: v["source"]["revision"] for k, v in requirements.items()} == expected


def test_only_read_only_job_runs_business_pack():
    jobs = yaml.safe_load((ROOT / ".github/workflows/update-assets.yml").read_text())["jobs"]
    read = jobs["verify-foundation"]
    assert read["permissions"] == {"contents": "read"}
    assert "secrets." not in str(read)
    editor = read["steps"][1]["with"]
    assert editor["repository"] == "hakoniwalab/hakoniwa-business-pack"
    assert len(bytes.fromhex(editor["ref"])) == 20
    assert editor["persist-credentials"] is False
    publish = jobs["propose"]
    assert publish["needs"] == "verify-foundation"
    assert "verify_foundation.py" not in str(publish)
    assert "--require-digest" in str(publish)


def setup_foundation(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    for path in (assets.STANDALONE, *assets.FOUNDATION_RECIPES):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes((ROOT / path).read_bytes())
    heads = {repo: old for repo, _, old, _ in assets.pins("foundation")}
    monkeypatch.setattr(assets, "head", lambda repo, branch: heads[repo])
    return heads


def run_test_editor(editor, command, option, path, *args):
    assert option == "--recipe"
    assert path.name in {p.name for p in assets.FOUNDATION_RECIPES}
    data = yaml.safe_load(path.read_text())["foundation_requirements"]
    if command == "outdated":
        return json.dumps({"pins": [
            {"kind": "foundation", "component": k, "current_sha": v["source"]["revision"]}
            for k, v in data.items()
        ]})
    assert command == "update-revision"
    _, name, old, new, write = args
    assert write == "--write" and data[name]["source"]["revision"] == old
    assert path.read_text().lower().count(old) == 1
    path.write_text(path.read_text().replace(old, new))


def test_group_verification_precedes_writes(monkeypatch, tmp_path):
    heads = setup_foundation(monkeypatch, tmp_path)
    monkeypatch.setattr(verify_foundation, "run_editor", run_test_editor)
    heads["hakoniwalab/hakoniwa-core-pro"] = "a" * 40
    heads["hakoniwalab/hakoniwa-pdu-endpoint"] = "b" * 40
    held = "hakoniwalab/hakoniwa-pdu-python"
    heads[held] = "c" * 40
    monkeypatch.setattr(assets, "HOLDS", {held: "hold"})
    files, _ = assets.plan("foundation")
    assert len(files) == 5
    digest = verify_foundation.verify("editor", files)
    body = tmp_path / "body.md"
    args = ["update_assets", "foundation", "--write", str(body), "--require-digest"]
    for value in ("", digest):
        heads["hakoniwalab/hakoniwa-core-pro"] = "d" * 40
        monkeypatch.setattr(sys, "argv", [*args, value])
        with pytest.raises(SystemExit):
            assets.main()
        assert not body.exists()
        assert all(p.read_bytes() == (ROOT / p).read_bytes() for p in files)
    heads["hakoniwalab/hakoniwa-core-pro"] = "a" * 40
    assets.main()
    assert held not in body.read_text()
    assert all(p.read_text() == content for p, content in files.items())


def test_verify_unchanged_pins_and_reject_partial_updates(monkeypatch, tmp_path):
    heads = setup_foundation(monkeypatch, tmp_path)
    monkeypatch.setattr(verify_foundation, "run_editor", run_test_editor)
    repo = "hakoniwalab/hakoniwa-core-pro"
    old = heads[repo]
    heads[repo] = "a" * 40
    files, _ = assets.plan("foundation")
    last = assets.FOUNDATION_RECIPES[-1]
    del files[last]
    with pytest.raises(ValueError, match="proposed changes"):
        verify_foundation.verify("editor", files)
    assert last.read_bytes() == (ROOT / last).read_bytes()
    heads[repo] = old
    heads["hakoniwalab/hakoniwa-business-pack"] = "b" * 40
    last.write_text(last.read_text().replace(old, "c" * 40))
    files, _ = assets.plan("foundation")
    with pytest.raises(ValueError, match="pins disagree"):
        verify_foundation.verify("editor", files)


def test_foundation_rejects_duplicate_json_keys(monkeypatch, tmp_path):
    setup_foundation(monkeypatch, tmp_path)
    path = assets.STANDALONE
    path.write_text(path.read_text().replace('"foundation":', '"foundation": {}, "foundation":'))
    with pytest.raises(ValueError, match="Duplicate JSON key"):
        verify_foundation.verify("editor", {})
