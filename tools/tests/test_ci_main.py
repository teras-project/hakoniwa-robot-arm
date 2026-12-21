from pathlib import Path

import yaml


def test_only_smoke_runs_on_main_push():
    workflows = Path(__file__).resolve().parents[2] / ".github/workflows"
    configs = {
        p.name: yaml.load(p.read_text(), Loader=yaml.BaseLoader)
        for p in workflows.glob("*.yml")
    }
    assert [k for k, v in configs.items() if "push" in v["on"]] == ["main-smoke.yml"]
    main = configs["main-smoke.yml"]
    assert main["on"]["push"]["branches"] == ["main"]
    assert set(main["jobs"]) == {"standalone", "ros2"}
    for name, job in main["jobs"].items():
        assert job["with"] == {"robots": '["nova5"]', "smoke": "true"}
        child = configs[Path(job["uses"]).name]
        assert child["on"]["workflow_call"]["inputs"]["smoke"]["default"] == "false"
        assert "with" not in configs["weekly.yml"]["jobs"][name]
    assert "lightweight" in configs["standalone.yml"]["jobs"]
