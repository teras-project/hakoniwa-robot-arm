# Simulator architecture

[日本語](architecture.md) · [Quick start](../../README.md)

## ROS 2 connections for Nova5

The diagram shows the virtual Dobot services for Nova5. FR5 and SO-101 use trajectory and state topics without the Dobot services or PDU-RPC.

The simulator side and the ROS 2 side are separated by TCP. The official Dobot ROS services go through the Service Bridge and PDU-RPC to the Dobot Native Asset; the joint states go from the existing TCP/PDU Bridge to `/joint_states_robot` (remapped). ROS services and topics end on the ROS 2 side.

```mermaid
flowchart LR
  subgraph SIM["Simulator side<br/>Host / Docker"]
    SimApp["Dobot Native Asset<br/>MuJoCo + Hakoniwa Robot Runtime"]
    Core["Hakoniwa core<br/>(SHM)"]
    PduBridge["Hakoniwa PDU<br/>TCP Bridge (state)"]
    Rpc["PDU-RPC server<br/>TCP 54020"]
    SimApp -->|"JointState PDU"| Core
    Core --> PduBridge
    Rpc -->|"Dobot request"| SimApp
  end

  subgraph ROS["ROS 2 side (Jazzy)<br/>Ubuntu / Docker"]
    RosBridge["Hakoniwa ROS topic Bridge"]
    Service["Dobot Service Bridge"]
    ControlNode["Control node"]
    MonitorNode["Monitor node"]
    ControlNode -->|"/dobot_bringup_ros2/srv/*<br/>dobot_msgs_v4/srv/*"| Service
    RosBridge -->|"/joint_states_robot<br/>sensor_msgs/msg/JointState"| MonitorNode
  end

  PduBridge -->|"TCP (default port 54001)"| RosBridge
  Service -->|"TCP (default port 54020)"| Rpc
```

### Simulator side

On the simulator side, MuJoCo and the Hakoniwa Robot Runtime simulate the physics, receive the Dobot services and output the joint states. PDU-RPC sends the service requests to the Native Asset, and the Hakoniwa PDU TCP Bridge relays the joint states in shared memory to the ROS 2 side. You can run with the Viewer or headless.

### ROS 2 side

By default, `dobot.launch.py` starts the Hakoniwa Service Bridge and topic Bridge together. Control uses `dobot_msgs_v4/srv/GetAngle`, `MovJ`, `ServoJ` and others; observation uses `sensor_msgs/msg/JointState`. The joint mode of the virtual `MovL` is an approximation in joint space, not a Cartesian straight line, and the virtual `DO` provides only the state / pulses of outputs 1 to 24, with no physical gripper. See [Supported APIs and safety notes](../procedures/ros2/arm-operations.md).

### Hakoniwa Robot Runtime

The Hakoniwa Robot Runtime is a common base that assembles each robot's behaviour and communication from definition files. Mainly from the following inputs, it builds the physical model, control inputs, state outputs and communication paths:

- the Hakoniwa asset manifest
- the MuJoCo model (MJCF)
- PDU definitions and PDU communication definitions
- actuator, controller and sensor settings

This repository owns the values and the combination of settings files for each supported robot; the meaning of each item, the references between them and the validation rules are defined in `hakoniwa-robot-runtime`. Normal use needs no change to these settings. To change a robot's configuration or control method, see:

- [Robot Runtime Configuration](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/main/docs/configuration.md): settings and references of the asset manifest, runtime, actuators, controllers, state outputs, PDUs and endpoints
- [Robot Runtime Design](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/main/docs/design.md): the runtime's responsibilities, internal structure and boundary with the adapters
- [Runtime-owned JSON Schemas](https://github.com/hakoniwalab/hakoniwa-robot-runtime/tree/main/schemas): machine-readable settings schemas owned by the runtime
- [Hakoniwa PDU Endpoint Schemas](https://github.com/hakoniwalab/hakoniwa-pdu-endpoint/tree/main/config/schema): the reference for PDU definitions, PDU types, endpoints, caches and communication formats

As a concrete example, Nova5 uses the following files. FR5 / SO-101 / MathScavator9000 have their own settings under `recipes/<robot>/`.

| Setting | Nova5 file | Main role |
| --- | --- | --- |
| Asset Manifest | [`recipes/nova5/asset-manifest.json`](../../recipes/nova5/asset-manifest.json) | The entry that ties together the model, PDUs, endpoint and runtime components |
| Runtime | [`recipes/nova5/config/runtime.json`](../../recipes/nova5/config/runtime.json) | Common settings of the actuator runtime and the command timeout |
| MuJoCo actuator | [`recipes/nova5/actuator.yaml`](../../recipes/nova5/actuator.yaml) | `kp`, `dampratio` and `ctrlrange` of the position actuators. A gain change needs a new Forge; for tuning, see [Model Forge](../reference/model-forge.md#4-kpとdampratioの調整) (Japanese) |
| Actuator / Controller / State Output | [`recipes/nova5/config/`](../../recipes/nova5/config) | Joint binding, trajectory control, joint state output |
| PDU Definition / Types | [`recipes/nova5/config/pdu/`](../../recipes/nova5/config/pdu) | The PDU robot, channels and message types Nova5 uses |
| Endpoint | [`recipes/nova5/config/endpoint/nova5_endpoint.json`](../../recipes/nova5/config/endpoint/nova5_endpoint.json) | The PDU definition and the choice of communication backend |

Do not edit by hand the `launcher.json` that `nova5.py configure` generates in the work directory, or the MJCF that Forge generates. The Dobot configuration switches the launcher with a [dedicated conversion tool](../procedures/ros2/dobot-build.md); apply it again after each configure. For which changes need Forge, configure or build, where things are generated and how to check a change, see [Configuration workflow](configuration-workflow.md).

## Relation to the Hakoniwa Business Pack

[hakoniwa-business-pack](https://github.com/hakoniwalab/hakoniwa-business-pack) is the Composer that manages the dependencies, the common runtime environment and the build steps of Hakoniwa simulations. This repository provides the robot-specific models, settings and applications, and uses the Business Pack's Workspace, Foundation and Recipe mechanisms to build and separate the environments.

```mermaid
flowchart LR
  Recipe["Recipe<br/>requirements and build steps"] --> Composer["Business Pack<br/>Composer"]
  Composer --> Sources["Dependency repositories<br/>clone / revision resolution"]
  Composer --> Foundation["Foundation<br/>common runtime"]
  Composer --> Work["Workspace<br/>separated outputs"]
  Foundation --> Arm["Nova5<br/>configure / build / start"]
  Work --> Arm
```

### Workspace

A Workspace separates the Foundation in use and the generated files from other working environments. `workspace.py enter --workdir <path>` opens a dedicated shell and sets the chosen path as `HAKONIWA_WORK_DIR`. The child shell starts at the root of the `hakoniwa-business-pack` repository (where the `tools/` directory is). The Foundation, Forge and Recipe builds, settings, logs and sessions are generated under the chosen work directory, not the current directory.

### Foundation

The Foundation is Hakoniwa's common runtime environment, reused by several simulations. For Nova5, the Hakoniwa core, the PDU Endpoint, the PDU Bridge, the Python API, the Launcher and the runtime settings are built under `HAKONIWA_WORK_DIR/foundation/`.

### Recipe

A Recipe is a YAML file that describes what is needed, which revisions to use, and what to build and check. The Business Pack's `tools/recipe.py` reads a Recipe and does the following:

- `plan`: shows the planned clones, checkouts, reuse and Foundation builds
- `configure`: prepares the dependency repositories and builds the required Foundation and Python dependencies
- `doctor`: checks that the Foundation and the Recipe's dependencies are ready to run

This repository's `tools/recipe/<robot>.py` uses that environment to run each robot's Forge, configure, build, start and stop. For the entry points and how to swap them, see [Supported robots](../reference/robots.md).
