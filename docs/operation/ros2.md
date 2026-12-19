# ROS 2 Humble・Jazzy から仮想アームを操作する

[Ubuntu で ROS 2 用に構築](../installation/ros2.md)してから、ROS や仮想環境を有効にしていない端末を3つ開き、いずれも `hakoniwa-robot-arm` のルートに移動します。アームは ROS 2 から指令が届くまで待機します。`--headless` で構築した場合は画面を表示しません。

## 手動で起動と受信を確認する

1台ずつ実行します。各端末で構築時と同じ機種とディストリビューションを指定します。Jazzy では `distro=jazzy`、`work_base=../work-ros2` に変更します。生成先を変更した場合は profile のパスも読み替えてください。

```bash
robot=nova5
distro=humble
work_base=../work-ros2-humble
```

端末2と3では、同じドメインとローカル探索設定を使います。

```bash
export ROS_DOMAIN_ID=73
if [[ "$distro" == humble ]]; then
  export ROS_LOCALHOST_ONLY=1
else
  export ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
fi
```

**端末1** でシミュレータとホスト側の TCP Bridge を起動します。起動済みなら端末2へ進みます。

```bash
./run.sh --robot "$robot" --ros2 "$distro" start
./run.sh --robot "$robot" --ros2 "$distro" status
```

**端末2** で `RUNNING` を確認した機種の Bridge を起動します。ROS 端末間では、他の機器が使用していない同じ `ROS_DOMAIN_ID` を使います。

```bash
source "$work_base/$robot/active-profiles/activate-host-ros-bridge.bash"
work="$HAKONIWA_WORK_DIR"
if [[ $robot == nova5 ]]; then
  source "$work/dobot-ros/install/setup.bash"
  source "$work/dobot-types/activate.bash"
  source "$work/dobot-apps/install/setup.bash"
  ros2 launch hakoniwa_dobot dobot.launch.py backend:=virtual \
    service_binding:="$work/dobot-services/dobot-services.json" \
    offset_dir:="$work/dobot-types/pdu/offset" \
    rpc_output:="$work/dobot-services/rpc" topic_binding:="$HAKONIWA_ROS_BINDING"
else
  ros2 run hakoniwa_pdu_ros bridge --config "$HAKONIWA_ROS_BINDING" \
    --ros-args -r /pdu/joint_states:=/joint_states
fi
```

FR5・SO-101 の軌道入力は `/joint_trajectory` です。固定版の Bridge は状態出力に `/pdu` を付けるため、上記の例で `/joint_states` にリマップしています。

**端末3** で、端末1・2と同じ機種を指定して1件受信し、機種に対応する6関節の名前を確認します。

```bash
source "$work_base/$robot/active-profiles/activate-host-ros-monitor.bash"
topic=/joint_states
if [[ $robot == nova5 ]]; then topic=/joint_states_robot; fi
ros2 topic echo --once --qos-reliability best_effort "$topic" sensor_msgs/msg/JointState
```

### 仮想アームに指令を送る

起動直後のモデルで、端末3から機種に応じて次のどちらかを実行します。**実機ドライバを起動していない、外部機器から隔離した仮想環境だけで試してください。** `ros2 node list --no-daemon --spin-time 2` で意図しないノードや実機向けのノードが見えた場合は中止します。実機と同じ名前のサービスや topic が存在すると、指令が別の機器にも届くおそれがあります。

#### Nova5

端末2で `backend:=virtual` を選び、`/dobot_virtual_services` が動いていることを確認します。仮想専用の ROS グラフであることを確認してから、次の例で第1軸を動かします。

```bash
source "$HAKONIWA_WORK_DIR/dobot-ros/install/setup.bash"
python tools/dobot/virtual_ros_roundtrip.py --confirm-virtual --base-axis-only
```

指令の応答と到達角度が出力されます。実機用のサービスや `both` が有効な環境では実行しないでください。

#### FR5・SO-101

`ros2 topic info --no-daemon --spin-time 2 -v /joint_trajectory` で、この端末から指令を受けるノードが端末2で起動した仮想 Bridge だけであることを確認します。選択した機種のデモから最初の2点を読み取り、関節名と時刻を含むメッセージを1件送信します。

```bash
trajectory=$(python3 - "$robot" <<'PY'
import json
import sys
from pathlib import Path

robot = sys.argv[1]
if robot not in ("fr5", "so101"):
    raise SystemExit("Choose fr5 or so101")
demo = json.loads(Path("recipes", robot, "demo-trajectory.json").read_text())
points = []
for point in demo["points"][:2]:
    sec, ns = divmod(round(point["time_from_start"] * 1_000_000_000), 1_000_000_000)
    points.append({"positions": point["positions"], "time_from_start": {"sec": sec, "nanosec": ns}})
print(json.dumps({"joint_names": demo["joint_names"], "points": points}))
PY
) && ros2 topic pub --once /joint_trajectory trajectory_msgs/msg/JointTrajectory "$trajectory"
```

数秒後に次のコマンドで関節状態をもう一度読みます。指令前後の `position` を比較してください。第1関節の目標は FR5 が 0.30 rad、SO-101 が 0.35 rad です。

```bash
ros2 topic echo --once --qos-reliability best_effort "$topic" sensor_msgs/msg/JointState
```

### 停止する

端末2で Ctrl+C を押して ROS ノードを終了し、端末1でシミュレータを停止します。

> **Nova5 の既知の問題**　固定版の `hakoniwa-pdu-ros` では Ctrl+C で仮想サービスを終了すると、`service-server` が `rcl_shutdown already called` と表示して終了コード 1 になることがあります。[上流版の取り込みと終了処理の検証](https://github.com/teras-project/hakoniwa-robot-arm/issues/36)で追跡しています。ログを確認し、端末1でも次の停止操作を行ってください。再起動前に ROS 側にノードが残っていないことを確認します。

```bash
./run.sh --robot "$robot" --ros2 "$distro" stop
./run.sh --robot "$robot" --ros2 "$distro" status
```

## エラーの調査

まず `error:` の工程と直前のコマンド出力を確認します。以下のパスは作業先からの相対パスです。

| 工程 | 確認先 |
| --- | --- |
| ROS workspace | `$HAKONIWA_ROS2_WS/log/latest_build/`、`ros-workspace.json` |
| Nova5 の公式パッケージとサンプル | `dobot-ros/log/latest_build/`、`dobot-apps/log/latest_build/` |
| Nova5 の型・サービス生成と Native ビルド | `dobot-types/pdu/offset/`、`dobot-services/rpc/`、`dobot-rpc-build/CMakeCache.txt` |
| 起動と受信 | `recipes/<robot>-joint-trajectory-control/logs/` の Plant と Bridge の出力、端末2のログ、各端末の `ROS_DOMAIN_ID` |
