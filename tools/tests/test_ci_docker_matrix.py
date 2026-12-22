from pathlib import Path

import yaml


def test_each_selected_robot_runs_both_docker_configurations():
    path = Path(__file__).resolve().parents[2] / ".github/workflows/docker-only.yml"
    job = yaml.load(path.read_text(), Loader=yaml.BaseLoader)["jobs"]["docker"]
    matrix = job["strategy"]["matrix"]
    assert "inputs.robots" in matrix["robot"]
    assert matrix["mode"] == ["docker-only", "host-docker"]
    assert {x["mode"]: x["root"] for x in matrix["include"]} == {
        "docker-only": "work-docker-arms", "host-docker": "work-desktop",
    }
    for step in job["steps"]:
        run = step.get("run", "")
        if "./docker/arm.bash" in run:
            assert step["if"] == "matrix.mode == 'docker-only'"
        if "tools/desktop.py" in run:
            assert step["if"] == "matrix.mode == 'host-docker'"
            assert run.count("tools/desktop.py install") == 2
            assert "tools/desktop.py test" in run
        if "actions/cache" in step.get("uses", ""):
            assert "matrix.mode" in step["with"]["key"]
        if "actions/upload-artifact" in step.get("uses", ""):
            assert "matrix.mode" in step["with"]["name"]
