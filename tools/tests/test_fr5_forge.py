import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
import yaml

from recipes.fr5 import forge
from recipes.fr5.forge import HakoniwaComposerError, _prepare_urdf
from tools import standalone


SOURCE = """<robot name="test">
<link name="arm"/>
<joint name="tool" type="fixed">
  <parent link="arm"/><child link="gripper_Link"/>
</joint></robot>"""


def test_repair_only_copy_and_preserve_manual_changes(tmp_path):
    original, copy = tmp_path / "source", tmp_path / "normalized" / "copy"
    original.write_text(SOURCE)
    _prepare_urdf(original, copy)
    assert original.read_text() == SOURCE
    assert ET.parse(copy).find("joint") is None
    valid = SOURCE.replace("</robot>", '<link name="gripper_Link"/></robot>')
    copy.write_text(valid)
    _prepare_urdf(original, copy)
    assert copy.read_text() == valid
    _prepare_urdf(copy, tmp_path / "valid")
    assert (tmp_path / "valid").read_text() == valid
    copy.write_text(SOURCE)
    with pytest.raises(HakoniwaComposerError):
        _prepare_urdf(original, copy)
    assert copy.read_text() == SOURCE


@pytest.mark.parametrize("invalid", [
    "<broken>",
    SOURCE.replace('name="tool"', 'name="other"'),
    SOURCE.replace('type="fixed"', 'type="revolute"'),
    SOURCE.replace('link="arm"', 'link="missing"'),
    SOURCE.replace("gripper_Link", "other"),
])
def test_unknown_defects_are_not_repaired(tmp_path, invalid):
    original, copy = tmp_path / "source", tmp_path / "normalized"
    original.write_text(invalid)
    with pytest.raises(HakoniwaComposerError):
        _prepare_urdf(original, copy)
    assert not copy.exists()
    assert original.read_text() == invalid


@pytest.fixture
def forge_workspace(tmp_path, monkeypatch):
    """Exercise the real Forge lifecycle with local stand-ins for conversion tools."""
    catalog = tmp_path / "source.yaml"
    catalog.write_text(yaml.safe_dump({
        "repo": "https://example.org/fr5.git",
        "revision": "a" * 40,
        "files": ["arm.urdf"],
        "forge": {"entry_urdf": "arm.urdf", "normalized_urdf": "arm.urdf"},
    }))
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools/fetch.py").touch()
    monkeypatch.setenv("HAKONIWA_WORK_DIR", str(tmp_path))
    monkeypatch.setenv("HAKONIWA_MBODY_REGISTRY_ROOT", str(tmp_path))
    monkeypatch.setattr(forge, "SOURCE_YAML", catalog)
    fetches = []

    def run_tool(script, *args):
        if script.name == "fetch.py":
            fetches.append(yaml.safe_load(catalog.read_text())["revision"])
            dest = Path(args[args.index("--output-dir") + 1])
            dest.mkdir(parents=True, exist_ok=True)
            (dest / "arm.urdf").write_text(SOURCE)
        elif "--output" in args:
            args[args.index("--output") + 1].write_bytes(args[0].read_bytes())

    monkeypatch.setattr(forge, "_run_tool", run_tool)
    return tmp_path / "model-forge/fr5", catalog, fetches


def test_retry_after_forge_checks_source_before_reusing_normalized_urdf(forge_workspace, monkeypatch):
    root, catalog, fetches = forge_workspace
    installer = standalone.Installer(standalone.arguments(["install", "--robot", "fr5"]))

    def run_stage(stage, *args, **kwargs):
        if stage == "Forge model":
            forge.forge()
        if stage == "Build runtime":
            raise RuntimeError("simulated build failure")

    monkeypatch.setattr(installer, "inside", run_stage)
    with pytest.raises(RuntimeError, match="simulated build failure"):
        installer.install()
    assert not installer.report.exists()
    normalized = root / "normalized/arm.urdf"
    manual = '<robot name="manual"><link name="arm"/></robot>'
    normalized.write_text(manual)
    forge.forge()
    assert (root / "install/arm.urdf").read_text() == manual

    definition = yaml.safe_load(catalog.read_text())
    definition["revision"] = "b" * 40
    catalog.write_text(yaml.safe_dump(definition))
    with pytest.raises(HakoniwaComposerError, match="HAKONIWA_WORK_DIR") as error:
        installer.install()
    assert "a" * 40 in str(error.value) and "b" * 40 in str(error.value)
    assert fetches == ["a" * 40]
    assert normalized.read_text() == manual
    assert (root / "source/arm.urdf").read_text() == SOURCE


@pytest.mark.parametrize("directory", ["source", "normalized"])
def test_unverified_fr5_inputs_are_left_untouched(forge_workspace, directory):
    root, _, fetches = forge_workspace
    retained = root / directory / "arm.urdf"
    retained.parent.mkdir(parents=True)
    retained.write_text('<robot name="retained"/>')
    with pytest.raises(HakoniwaComposerError, match="HAKONIWA_WORK_DIR"):
        forge.forge()
    assert fetches == []
    assert retained.read_text() == '<robot name="retained"/>'


def test_partial_fetch_is_not_reused_on_retry(forge_workspace, monkeypatch):
    root, _, fetches = forge_workspace
    run_tool = forge._run_tool

    def interrupt_fetch(script, *args):
        run_tool(script, *args)
        raise OSError("interrupted fetch")

    with monkeypatch.context() as patch:
        patch.setattr(forge, "_run_tool", interrupt_fetch)
        with pytest.raises(OSError, match="interrupted fetch"):
            forge.forge()
    assert not (root / "source/arm.urdf").exists()
    assert not (root / "source.json").exists()
    forge.forge()
    assert fetches == ["a" * 40] * 2
