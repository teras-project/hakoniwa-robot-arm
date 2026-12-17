import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from so101_model import checksums, verify_install


@pytest.fixture
def model(tmp_path):
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets/jaw.stl").write_bytes(b"jaw")
    (tmp_path / "LICENSE").write_text("license")
    (tmp_path / "so101.xml").write_text(
        '<mujoco><compiler meshdir="assets"/><asset><mesh file="jaw.stl"/></asset></mujoco>'
    )
    (tmp_path / "SHA256SUMS").write_text(checksums(tmp_path))
    return tmp_path


def test_referenced_mesh_required_even_before_writing_checksums(model):
    verify_install(model)
    (model / "assets/jaw.stl").unlink()
    with pytest.raises(ValueError, match="jaw.stl"):
        checksums(model)


@pytest.mark.parametrize("name", ["LICENSE", "assets/jaw.stl", "so101.xml", "SHA256SUMS"])
def test_changed_file_is_detected(model, name):
    with (model / name).open("a") as handle:
        handle.write(" ")
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify_install(model)


def test_missing_checksum_file(model):
    (model / "SHA256SUMS").unlink()
    with pytest.raises(FileNotFoundError, match="SHA256SUMS"):
        verify_install(model)
