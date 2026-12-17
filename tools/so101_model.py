"""Generate and check the local SO-101 Forge file inventory."""

from __future__ import annotations

import hashlib
import xml.etree.ElementTree as ET
from pathlib import Path


def checksums(directory: Path) -> str:
    model = directory / "so101.xml"
    try:
        root = ET.parse(model)
    except ET.ParseError as exc:
        raise ValueError(f"Invalid SO-101 MJCF: {model}: {exc}") from exc

    compiler = root.find("compiler")
    meshes = sorted((directory / "assets").glob("*.stl"))
    required = {mesh.get("file") for mesh in root.findall("asset/mesh[@file]")}
    if not required or compiler is None or compiler.get("meshdir") != "assets":
        raise ValueError(f"Expected SO-101 mesh references under assets in {model}")
    missing = required.difference(path.name for path in meshes)
    if missing:
        raise ValueError(f"Missing SO-101 mesh in {directory / 'assets'}: {sorted(missing)}")

    lines = []
    for path in [directory / "LICENSE", model, *meshes]:
        if not path.is_file() or not path.stat().st_size:
            raise ValueError(f"Missing or empty SO-101 file: {path}")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        lines.append(f"{digest}  {path.relative_to(directory).as_posix()}\n")
    return "".join(lines)


def verify_install(directory: Path) -> None:
    # Reconstruct the list from the installed files. Never follow paths from SHA256SUMS.
    manifest = directory / "SHA256SUMS"
    if checksums(directory) != manifest.read_text(encoding="utf-8"):
        raise ValueError(f"SO-101 model checksum mismatch: {manifest}. Run Forge again.")
