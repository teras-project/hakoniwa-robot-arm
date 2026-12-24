"""Exercise ROS trajectory timing with the real demo and a virtual clock."""

from collections import deque
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.control import ros2_motion
from tools.control.check_motion import MotionCheck


def sample(demo, seconds):
    # Interpolate the commanded positions at the JointState rate (50 Hz).
    points = demo["points"]
    positions = points[-1]["positions"]
    for a, b in zip(points, points[1:]):
        if seconds <= b["time_from_start"]:
            fraction = (seconds - a["time_from_start"]) / (b["time_from_start"] - a["time_from_start"])
            positions = [x + fraction * (y - x) for x, y in zip(a["positions"], b["positions"])]
            break
    sec, nanosec = divmod(8_750_000_000 + round(seconds * 1e9), 1_000_000_000)
    stamp = SimpleNamespace(sec=sec, nanosec=nanosec)
    return SimpleNamespace(name=demo["joint_names"], position=positions, header=SimpleNamespace(stamp=stamp))


@pytest.fixture
def plant(monkeypatch):
    demo = json.loads((Path(__file__).resolve().parents[2] / "recipes/so101/demo-trajectory.json").read_text())
    initial = sample(demo, 0)
    check = MotionCheck(demo)
    check.observe(initial.name, initial.position)
    clock = SimpleNamespace(wall=0.0, step=0)
    monkeypatch.setattr(ros2_motion, "time", SimpleNamespace(monotonic=lambda: clock.wall))
    samples = deque()

    def run(advance):
        def spin_once(timeout_sec):
            clock.step += 1
            update = advance(clock, demo)
            if update is not None:
                samples.append(update)
        ros2_motion.wait_for_trajectory(SimpleNamespace(spin_once=spin_once), samples, initial, check)

    return clock, check, run


def test_slow_simulation_reaches_both_negative_excursions(plant, capsys):
    clock, check, run = plant

    def advance(t, demo):
        t.wall = t.step / 10  # the plant progresses at 0.2 simulated seconds per wall second
        if t.wall == check.timeout:
            assert check.pending == {"shoulder_pan", "wrist_roll"}
        return sample(demo, t.step / 50)

    run(advance)
    assert not check.pending and clock.wall == 16.9
    assert "3.380s simulated" in capsys.readouterr().out


@pytest.mark.parametrize("updates", [False, True])
def test_missing_or_frozen_clock_still_times_out(plant, updates):
    clock, check, run = plant

    def advance(t, demo):
        t.wall = t.step / 2
        return sample(demo, 0) if updates else None

    with pytest.raises(RuntimeError, match="0.000s simulated"):
        run(advance)
    assert clock.wall == check.timeout


def test_stationary_joint_fails_within_simulated_budget(plant):
    clock, check, run = plant

    def advance(t, demo):
        t.wall = t.step / 50
        state = sample(demo, t.wall)
        state.position[0] = 0
        return state

    with pytest.raises(RuntimeError, match="shoulder_pan"):
        run(advance)
    assert check.pending == {"shoulder_pan"}
    assert clock.wall == pytest.approx(check.timeout + 0.02)


def test_trickling_timestamps_cannot_extend_outer_deadline(plant):
    clock, check, run = plant

    def advance(t, demo):
        t.wall = t.step
        return sample(demo, t.step / 50)

    with pytest.raises(RuntimeError, match="45.000s wall"):
        run(advance)
    assert check.pending
