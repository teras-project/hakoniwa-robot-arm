"""Check the Foundation plan using Business Pack in a read-only job."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci import update_assets as assets


def run_editor(editor, *args):
    return subprocess.check_output(
        [sys.executable, "-I", editor, *args],
        text=True, env={"PATH": os.environ["PATH"], "HOME": os.environ["HOME"]},
    )


def unique_keys(pairs):
    data = dict(pairs)
    if len(data) != len(pairs):
        raise ValueError(f"Duplicate JSON key in {assets.STANDALONE}")
    return data


def verify(editor, files):
    current = assets.STANDALONE.read_text()
    original = json.loads(current, object_pairs_hook=unique_keys)["foundation"]
    proposed = files.get(assets.STANDALONE, current)
    target = json.loads(proposed, object_pairs_hook=unique_keys)["foundation"]
    for path in assets.FOUNDATION_RECIPES:
        with tempfile.TemporaryDirectory() as directory:
            staged = Path(directory) / path.name
            staged.write_bytes(path.read_bytes())
            for name, old in original.items():
                if target[name] != old:
                    run_editor(editor, "update-revision", "--recipe", staged,
                               "--foundation", name, old, target[name], "--write")
            if staged.read_text() != files.get(path, path.read_text()):
                raise ValueError(f"Business Pack and proposed changes disagree for {path}")
            # Check even unchanged pins, including holds and Business Pack-only updates.
            report = json.loads(run_editor(editor, "outdated", "--recipe", staged))
            pins = [(p["component"], p["current_sha"]) for p in report["pins"]
                    if p["kind"] == "foundation"]
            if sorted(pins) != sorted(target.items()):
                raise ValueError(f"Foundation pins disagree with {assets.STANDALONE} in {path}")
    return assets.foundation_digest(files)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("editor", type=Path)
    args = parser.parse_args()
    files, _ = assets.plan("foundation")
    digest = verify(args.editor, files)
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as output:
        print(f"digest={digest}", file=output)


if __name__ == "__main__":
    main()
