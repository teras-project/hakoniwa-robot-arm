# hakoniwa-robot-arm

English | [日本語](README.ja.md)

Simulate robot arms with Hakoniwa and MuJoCo. Watch a joint trajectory, inspect joint states or control a virtual arm from ROS 2 without connecting hardware.

<table>
  <tr>
    <td align="center"><a href="docs/operation/standalone.md"><img src="docs/media/nova5.gif" width="270" alt="DOBOT Nova5 following a joint trajectory"></a></td>
    <td align="center"><a href="docs/examples/so101-grasp.md"><img src="docs/media/so101-pick-and-place.gif" width="270" alt="SO-101 picking up a cube and placing it to the side"></a></td>
    <td align="center"><a href="docs/advanced/excavator/README.md"><img src="docs/media/excavator.gif" width="270" alt="MathScavator9000 excavator digging"></a></td>
  </tr>
  <tr>
    <td align="center">DOBOT Nova5 joint trajectory</td>
    <td align="center">SO-101 pick and place (separate setup)</td>
    <td align="center">Excavator (experimental, separate setup)</td>
  </tr>
</table>

## Supported robots and platforms

Choose an [arm](docs/reference/robots.md) with `--robot` and follow the setup guide for your platform. Most guides are in Japanese.

| Platform and setup | DOBOT Nova5<br>`nova5` | FAIRINO FR5<br>`fr5` | SO-101 follower<br>`so101` |
| --- | :---: | :---: | :---: |
| [Ubuntu 24.04](docs/installation/standalone.md#ubuntu-2404) | Standalone | Standalone | Standalone |
| [macOS (Apple Silicon)](docs/installation/standalone.md#macosapple-silicon) | Standalone | Standalone | Standalone |
| [Windows 11 x64 (PowerShell)](docs/installation/windows.md) | Standalone | Standalone | Standalone |
| [Ubuntu 24.04 + ROS 2 Jazzy](docs/installation/ros2.md) | Virtual Dobot services | Topics | Topics |
| [Linux + local Docker Engine](docs/installation/docker.md) | Headless test | Headless test | Headless test |

See [installer commands and options](docs/installation/README.md) for each platform. The SO-101 pick-and-place demo and Excavator use separate setups.

## Quick start

Run the Nova5 demo in **MuJoCo Viewer** on Ubuntu 24.04 or macOS (Apple Silicon). Use a machine with a display and install the [prerequisites for your OS](docs/installation/standalone.md#1-ホストを準備する). This demo runs without ROS 2 or Docker. The installer downloads the Business Pack and model, then builds the selected arm.

```bash
mkdir -p hakoniwa-robot-arm-workspace
cd hakoniwa-robot-arm-workspace
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd hakoniwa-robot-arm
robot=nova5
./install.sh --robot "$robot"
./run.sh --robot "$robot" start
```

The arm follows a preset trajectory. When you finish watching, stop the simulator in the same terminal and check for `TERMINATED`.

```bash
./run.sh --robot "$robot" stop
./run.sh --robot "$robot" status
```

Next time, run `./run.sh --robot nova5 start` from the repository root. To try another arm, set `robot=fr5` or `robot=so101` and repeat the install and start commands. See [Simulator controls](docs/operation/README.md).

## Automated tests and ROS 2

**For an automated motion check**, build with `--headless`. For example, run `./install.sh --robot fr5 --headless` followed by `./test.sh --robot fr5 --smoke`. The test checks motion and shuts down the simulator. See [CI coverage](docs/development/ci.md).

To [control the arm with ROS 2 Jazzy](docs/operation/ros2.md) on Ubuntu, add `--ros2 jazzy` to `install.sh` and `run.sh`, then start the ROS bridge in a separate terminal.

## Explore further

- [User guide](docs/README.md) — Installation, simulator controls and troubleshooting.
- [Examples](docs/examples/README.md) — Gamepad control, SO-101 pick and place and custom ROS 2 nodes.
- [Advanced setups](docs/advanced/README.md) — Real robot integration, host + Docker and Excavator.
- [Architecture](docs/design/architecture.en.md) — How Hakoniwa and MuJoCo work together.
- [Development](docs/development/README.md) — Building from source, configuration and testing.

## License and model sources

The repository's own code, settings and documentation use the [Apache License 2.0](LICENSE). [Dependencies](docs/license/dependencies.md) and [robot models](docs/license/robot-models.md) have their own terms. This repository does not ship the models or their generated derivatives.
