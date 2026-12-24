#!/usr/bin/env bash
# Tests that need neither a sibling checkout nor a generated model.
set -euo pipefail
cd "$(dirname -- "${BASH_SOURCE[0]}")/../.."
export PYTHONPATH=ros2_packages/hakoniwa_dobot
exec python3.12 -m pytest -q -rs \
    tools/tests/test_ci_*.py tools/tests/test_arm_build.py tools/tests/test_arm_motion.py tools/tests/test_arm_gamepad.py \
    tools/tests/test_standalone.py tools/tests/test_fr5_forge.py tools/tests/test_iiwa14_forge_tools.py \
    tools/tests/test_so101_model.py tools/tests/test_ros2_*.py tools/dobot/test
