import subprocess
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ci.select_tests import ROBOTS, SUITES, changed_paths, main, select


def test_only_documentation(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    package_doc = Path("ros2_packages/hakoniwa_dobot/README.md")
    package_doc.parent.mkdir(parents=True)
    package_doc.touch()
    jobs, _ = select([
        "README.md", "README.ja.md", "docs/guide.md", "docs/media/a.gif",
        "sources/models/fr5/README.md", "recipes/excavator/README.md", str(package_doc),
    ])
    assert not any(jobs.values())
    package_doc.unlink()
    jobs, _ = select([str(package_doc)])
    assert jobs["ros2"] == jobs["docker"] == list(ROBOTS)


@pytest.mark.parametrize("paths", [[], ["CMakeLists.txt"], ["unknown"], ["docs/setup.sh"], [".github/workflows/ros2.yml"]])
def test_default_to_all(paths):
    jobs, _ = select(paths)
    assert jobs.pop("standalone") == [*ROBOTS, "excavator", "iiwa14"]
    assert all(jobs[suite] == list(ROBOTS) for suite in SUITES if suite != "standalone")


@pytest.mark.parametrize(("path", "expected"), [
    ("install.ps1", {"windows"}),
    ("tools/install_ros2.py", {"docker", "ros2", "windows"}),
    ("docker/arm.bash", {"docker"}),
    ("install.sh", {"standalone", "ros2", "docker"}),
])
def test_platform(path, expected):
    jobs, _ = select([path])
    assert {suite for suite, arms in jobs.items() if arms} == expected


def test_union_per_suite():
    jobs, _ = select(["README.md", "tools/recipe/fr5.py", "recipes/fr5/config/a",
                      "sources/models/so101/source.yaml", "test.ps1"])
    assert jobs["windows"] == list(ROBOTS)
    for suite in ("standalone", "ros2", "docker"):
        assert jobs[suite] == ["fr5", "so101"]


def test_full_pr_diff_includes_old_name_and_earlier_commits(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)

    def git(*args):
        return subprocess.check_output(["git", "-c", "user.name=test", "-c", "user.email=test@example.org", *args])

    git("init", "-q")
    Path("install.ps1").write_text("example")
    git("add", ".")
    git("commit", "-qm", "base")
    git("mv", "install.ps1", "README.md")
    git("commit", "-qm", "move script")
    Path("README.md").write_text("new text")
    git("commit", "-qam", "docs")
    jobs, _ = select(changed_paths("HEAD~2", "HEAD"))
    assert jobs["windows"] == list(ROBOTS)
    assert not jobs["standalone"]


def test_diff_failure_runs_all(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    for key in ["BASE_SHA", "HEAD_SHA", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"]:
        monkeypatch.setenv(key, key)
    main()
    assert 'windows=["nova5", "fr5", "so101"]' in Path("GITHUB_OUTPUT").read_text()
    assert "missing or empty diff" in Path("GITHUB_STEP_SUMMARY").read_text()


@pytest.mark.parametrize("path", ["recipes/excavator/model.yaml", "sources/models/excavator/x", "tools/recipe/excavator.py"])
def test_excavator_only(path):
    jobs, _ = select([path])
    assert jobs == dict(standalone=["excavator"], windows=[], ros2=[], docker=[])


@pytest.mark.parametrize("path", ["recipes/iiwa14/config/model/wrist-payload.json", "sources/models/iiwa14/x",
                                  "tools/recipe/iiwa14.py", "tools/configure_iiwa14_mjcf.py"])
def test_iiwa_only(path):
    jobs, _ = select([path])
    assert jobs == dict(standalone=["iiwa14"], windows=[], ros2=[], docker=[])


def test_sensor_reader_selection():
    jobs, _ = select(["tools/control/read_wrench.py"])
    assert jobs == dict(standalone=["so101", "iiwa14"], windows=[], ros2=[], docker=[])


def test_representative_and_specific_changes_combine():
    jobs, _ = select(["run.sh", "tools/recipe/fr5.py", "tools/tests/test_ci_selection.py"])
    assert jobs["standalone"] == jobs["ros2"] == ["nova5", "fr5"]
    assert jobs["windows"] == jobs["docker"] == ["fr5"]


def test_desktop_cross_runner():
    jobs, _ = select(["tools/desktop.py"])
    assert jobs == dict(standalone=[], windows=["nova5"], ros2=[], docker=list(ROBOTS))


def test_lightweight_only():
    jobs, _ = select(["tools/tests/test_ci_docs.py", "tools/ci/report_weekly.py"])
    assert not any(jobs.values())


def test_force_full(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("FULL_CI", "true")
    monkeypatch.setattr("ci.select_tests.changed_paths", lambda *args: ["README.md"])
    for key in ["BASE_SHA", "HEAD_SHA", "GITHUB_OUTPUT", "GITHUB_STEP_SUMMARY"]:
        monkeypatch.setenv(key, key)
    main()
    output = Path("GITHUB_OUTPUT").read_text()
    assert "excavator" in output and output.count("so101") == 4 and output.count("iiwa14") == 1
    assert "full-ci label" in Path("GITHUB_STEP_SUMMARY").read_text()
