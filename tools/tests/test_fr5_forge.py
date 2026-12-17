import xml.etree.ElementTree as ET

import pytest

from recipes.fr5.forge import HakoniwaComposerError, _prepare_urdf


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
