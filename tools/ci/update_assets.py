"""Plan one asset PR from a clean checkout. Never execute upstream code."""

import argparse
import base64
import hashlib
import json
import re
import subprocess
from pathlib import Path

# Keep holds in version control so the reason survives a closed PR.
HOLDS = {"model-fr5": "FR5WM.urdf removed upstream (#65)"}
GROUPS = ("runtime", "foundation", "simulation", "ros", "dobot",
          "model-nova5", "model-fr5", "model-so101")
STANDALONE = Path("versions/standalone.json")
ROS = Path("tools/dobot/versions.json")
FOUNDATION_RECIPES = tuple(
    Path(f"recipes/{arm}/{arm}-joint-trajectory-control.yaml")
    for arm in ("nova5", "fr5", "so101", "excavator", "iiwa14")
)


def foundation_digest(files):
    """Bind publication to the exact contents checked in the read-only job."""
    proposal = {str(path): files[path] if path in files else path.read_text()
                for path in (STANDALONE, *FOUNDATION_RECIPES)}
    return hashlib.sha256(json.dumps(proposal, sort_keys=True).encode()).hexdigest()


def github(path):
    return subprocess.check_output(["gh", "api", path], text=True).strip()


def head(repo, branch):
    return json.loads(github(f"repos/{repo}/git/ref/heads/{branch}"))["object"]["sha"]


def mujoco_version(repo, sha):
    value = github(f"repos/{repo}/contents/MUJOCO_VERSION.txt?ref={sha}")
    # The contents endpoint returns base64 in its JSON response.
    return base64.b64decode(json.loads(value)["content"]).decode().strip()


def pins(group):
    if group.startswith("model-"):
        model = Path("sources/models") / group.removeprefix("model-")
        source = model / "source.yaml"
        fields = dict(re.findall(r"^(repo|branch|revision): (\S+)$", source.read_text(), re.M))
        repo = fields["repo"].removeprefix("https://github.com/").removesuffix(".git")
        yield repo, fields["branch"], fields["revision"], [source, model / "LICENSE_INFO.yaml"]
        return
    if group in ("ros", "dobot"):
        for name, sha in json.loads(ROS.read_text()).items():
            if name == "DOBOT_6Axis_ROS2_V4":
                if group == "dobot":
                    yield f"Dobot-Arm/{name}", "jazzy", sha, [ROS]
            elif group == "ros":
                yield f"hakoniwalab/{name}", "main", sha, [ROS]
        return

    data = json.loads(STANDALONE.read_text())
    if group == "runtime":
        runtime = data["runtime"]
        repo = runtime["url"].removeprefix("https://github.com/").removesuffix(".git")
        yield repo, "main", runtime["revision"], [STANDALONE]
        return
    elif group == "foundation":
        deps = {"hakoniwa-business-pack": data["hakoniwa-business-pack"], **data["foundation"]}
    else:
        deps = data["recipe"]
    for name, sha in deps.items():
        paths = [STANDALONE]
        if name in data["foundation"]:
            paths.extend(FOUNDATION_RECIPES)
        yield f"hakoniwalab/{name}", "main", sha, paths


def plan(group):
    files = {}
    changes = []
    if group in HOLDS:
        print(f"Hold {group} ({HOLDS[group]})")
        return files, changes

    def replace(path, old, new):
        text = files.setdefault(path, path.read_text())
        if text.count(old) != 1:
            raise ValueError(f"Expected one {old} in {path}")
        files[path] = text.replace(old, new)

    for repo, branch, old, paths in pins(group):
        if repo in HOLDS:
            print(f"Hold {repo} ({HOLDS[repo]})")
            continue
        if not re.fullmatch(r"[\w.-]+/[\w.-]+", repo) or not re.fullmatch(r"[\w./-]+", branch):
            raise ValueError(f"Invalid GitHub source {repo} {branch}")
        new = head(repo, branch)
        if not all(re.fullmatch("[0-9a-f]{40}", sha) for sha in (old, new)):
            raise ValueError(f"Invalid revision for {repo}")
        if old == new:
            continue
        for path in paths:
            replace(path, old, new)
        changes.append(f"- [{repo} ({branch})](https://github.com/{repo}/compare/{old}...{new}) "
                       f"`{old}` → `{new}`")
        if repo == "hakoniwalab/hakoniwa-mujoco-robots":
            version = mujoco_version(repo, new)
            if not re.fullmatch(r"\d+\.\d+\.\d+", version):
                raise ValueError("Unexpected MUJOCO_VERSION.txt")
            for robot in ("fr5", "nova5"):
                path = Path(f"recipes/{robot}/model-forge-requirements.txt")
                previous, = re.findall(r"^mujoco-core==(\d+\.\d+\.\d+)$", path.read_text(), re.M)
                if previous != version:
                    replace(path, f"mujoco-core=={previous}", f"mujoco-core=={version}")
                    changes.append(f"- {robot} Forge MuJoCo {previous} → {version}")
    return files, changes


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("group", choices=GROUPS)
    parser.add_argument("--write", type=Path, metavar="PR_BODY", help="apply pins and save PR description")
    parser.add_argument("--require-digest", help="require this validated Foundation proposal")
    args = parser.parse_args()
    files, changes = plan(args.group)
    if args.require_digest is not None:
        if args.group != "foundation" or args.require_digest != foundation_digest(files):
            parser.error("missing or mismatched Foundation validation, rerun the workflow")
    if not changes:
        print(f"No updates for {args.group}")
        return
    body = "## Dependency updates\n\n" + "\n".join(changes)
    if args.group.startswith("model-"):
        body += "\n\nCheck the files, license, joint definitions and physical behavior."
    body += "\n\nReview the affected arms in Checks. Auto-merge is disabled.\n\n---\n\n## 日本語\n\n上記の依存更新候補について、"
    if args.group.startswith("model-"):
        body += "取得対象、ライセンス、関節定義と物理挙動を確認してください。"
    body += "この PR の Checks で対象機種の試験結果を確認してください。自動マージは行いません。\n"
    print(body)
    if args.write:
        for path, text in files.items():
            path.write_text(text)
        args.write.write_text(body)


if __name__ == "__main__":
    main()
