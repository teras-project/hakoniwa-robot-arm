# Ubuntu 24.04 で ROS 2 Jazzy と仮想アームを使う

| `--robot` | 構築するもの | ROS 側で確認する関節状態 |
| --- | --- | --- |
| `nova5` | Dobot 仮想サービス、Native RPC、専用 Asset、状態配信用 Bridge | `/joint_states_robot` |
| `fr5` | FR5 用 TCP Bridge と軌道・状態の binding | `/joint_states` |
| `so101` | SO-101 用 TCP Bridge と軌道・状態の binding | `/joint_states` |

この手順は同一ホスト内のシミュレーション用です。TCP 接続先と待ち受けは `127.0.0.1` です。Nova5 は公式リポジトリの `dobot_msgs_v4` と `dobot_demo` だけを使い、実機ドライバはビルドも起動もしません。FR5 と SO-101 には Dobot パッケージや RPC を導入しません。

## ホストの準備と構築

1. [Ubuntu の前提パッケージと clone 手順](../host-standalone/installer.md#1-ホストを準備する)に従って Robot Arm を準備します。
2. [ROS 2 Jazzy の Ubuntu 向け手順](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)で ROS 2 の apt リポジトリを設定し、以下を導入します。インストーラは OS パッケージを変更しません。

```bash
sudo apt update
sudo apt install -y ros-jazzy-ros-base python3-colcon-common-extensions bubblewrap
```

3. ROS、Foundation、venv を有効にしていない Bash で、`hakoniwa-robot-arm` のルートから実行します。シェルの起動時に自動で setup を読み込む場合も、未設定の端末を使ってください。

```bash
robot=nova5  # fr5 または so101 も選択可能
./install.sh --robot "$robot" --ros2 jazzy --check
```

**Viewer で操作する場合**は次のコマンドで構築し、[端末ごとの起動手順](#手動で起動と受信を確認する)へ進みます。

```bash
./install.sh --robot "$robot" --ros2 jazzy
```

**画面なしで自動確認する場合**は次のコマンドで構築し、続けて動作試験を行います。

```bash
./install.sh --robot "$robot" --ros2 jazzy --headless --non-interactive
```

`--check` は通信や生成を行わず、ホストのツール、Jazzy のパッケージ、システム Python、出力先を確認します。表示された不足パッケージを追加して再実行してください。構築には GitHub と Python パッケージへのアクセスが必要です。`--headless` を外すと Viewer 付きになります。

`[OK] Installed` が表示されたら構築完了です。Workspace、Runtime、TCP Bridge、ROS、機種別の各 doctor と依存バージョンの照合が済んでいます。

## ROS 2 経由で動きを自動確認する

構築した機種と作業先を使います。ROS の setup や端末 profile は読み込まず、シミュレータを起動していない通常の Bash で実行します。

```bash
./test.sh --robot "$robot" --ros2 jazzy --smoke
```

テストは Bubblewrap でネットワーク、IPC、PID を分離し、DDS と箱庭の共有メモリ、Launcher セッション、ログも実行ごとに分けます。ネットワークにはループバックだけを用意します。ユーザー名前空間を利用できない環境や、外部に接続する設定、想定外の ROS ノードを検出した場合は指令を送りません。分離できない場合は、対応する Ubuntu ホストか下記の GitHub Actions を使ってください。

| 機種 | 確認内容 |
| --- | --- |
| Nova5 | 仮想サービスと `/joint_states_robot` を確認後、[既存のサービス試験](../../../tools/dobot/virtual_ros_roundtrip.py)を実行。ServoJ の受理、GetAngle での移動途中の角度、Stop 後の保持と再開、MovJ の順次実行、MovL の応答、JointState の第1関節の変位を確認 |
| FR5、SO-101 | 機種別デモ軌道を `/joint_trajectory` に送信。`/joint_states` で6関節の名前と有限値を照合し、[standalone と同じ基準](../host-standalone/installer.md#3-シミュレータで動きを確認する)で動作途中の変位を確認 |

Nova5 は `--base-axis-only` で肩を 0° に保ち、第1軸で MovJ の順次実行と MovL の関節目標を確認します。重力補償のない `nova5.contact.xml` では、従来のデモの肩指令 −8° に対して実測値が約 −10.27° に落ち着き、1件目の到達判定を満たさないためです。従来の肩を動かすシナリオは `virtual_ros_roundtrip.py` の既定として残しています。

Jazzy の試験ではインストール済みの Bridge と仮想サービスのノードをテスト側で管理し、ノードを破棄してから ROS を終了します。手動起動用の `ros2 launch` のシグナル処理は試験の対象外です。`--ros2 jazzy` を省略すると standalone 用の試験になります。

終了コードが 0 で、`ROS nodes stopped` と `Launcher TERMINATED` が表示されたら成功です。タイムアウトは ROS 側が90秒、分離環境全体が150秒です。失敗時は表示された作業先の `ros2-test-*/test.log`、Plant と TCP Bridge の `.out` と `.err` を確認してください。同じコマンドで再試験できます。

[ROS 2 Jazzy arms](../../../.github/workflows/ros2.yml) は [PR の変更範囲](../../ci.md)に応じて実行します。main への push、週1回の定期実行、手動実行では全機種を検証します。各機種を別々の Ubuntu 24.04 runner で構築し、同じコマンドで試験します。Actions の `jazzy-<robot>-diagnostics` にはチェック結果、依存の記録と試験ログが、失敗時の `jazzy-<robot>-build` にはビルドログが7日間保存されます。

Ubuntu 24.04 で `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` と表示された場合は、[Ubuntu のユーザー名前空間に関する制限](https://documentation.ubuntu.com/release-notes/24.04/#unprivileged-user-namespace-restrictions)とホストの AppArmor 設定を確認してください。Actions はビルド前に分離を試し、必要な場合だけ一時 runner の `/usr/bin/bwrap` に `userns` を許可します。ローカルのスクリプトはホストの権限設定を変更しません。

## 生成先と再実行

- 既定の作業先は `../work-ros2/<robot>`、ROS workspace はその下の `ros2/` です。変更する場合は実行前に `HAKONIWA_WORK_DIR` と、必要に応じて `HAKONIWA_ROS2_WS` を指定します。専用の空ディレクトリか同じ機種・作業先で作成したものを使ってください。
- Foundation の Python は `foundation/install/python`、ROS 用 venv は ROS workspace の `venv` にあります。後者は `/usr/bin/python3` から作成します。各ビルドに必要な setup は子プロセス内で読み込みます。
- [共通依存の選択と再実行](../host-standalone/installer.md#生成先と再実行)に加え、[ROS 用の固定版](../../../tools/dobot/versions.json)を作業先の `sources/<robot>/ros2/` に取得します。ROS 用 Endpoint は Foundation と別にビルドします。成功時の `standalone-versions.json` には `ros2` と `repositories` 内の `ros2/` 付きの依存が追加されます。
- 再構築前にシミュレータを停止してください。生成した Launcher と binding は毎回作り直します。手動設定は別の場所に保管してください。依存の SHA 不一致やローカル変更で停止した場合は、既存のソースを残して新しい作業先・ROS workspace を選べます。

## 手動で起動と受信を確認する

1台ずつ実行します。以下は既定の作業先の例です。各端末で同じ機種を選び、生成先を変更した場合は profile のパスを読み替えてください。

**端末1** で[シミュレータを起動](../run.md)します。起動済みなら端末2へ進みます。

```bash
robot=nova5
./run.sh --robot "$robot" --ros2 jazzy start
./run.sh --robot "$robot" --ros2 jazzy status
```

**端末2** で `RUNNING` を確認した機種の Bridge を起動します。ROS 端末間では、他の機器が使用していない同じ `ROS_DOMAIN_ID` を使います。

```bash
robot=nova5
export ROS_DOMAIN_ID=73 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
source "../work-ros2/$robot/profiles/activate-host-ros-bridge.bash"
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
robot=nova5
export ROS_DOMAIN_ID=73 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
source "../work-ros2/$robot/profiles/activate-host-ros-monitor.bash"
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
./run.sh --robot "$robot" --ros2 jazzy stop
./run.sh --robot "$robot" --ros2 jazzy status
```

## エラーの調査

まず `error:` の工程と直前のコマンド出力を確認します。以下のパスは作業先からの相対パスです。

| 工程 | 確認先 |
| --- | --- |
| ROS workspace | `$HAKONIWA_ROS2_WS/log/latest_build/`、`ros-workspace.json` |
| Nova5 の公式パッケージとサンプル | `dobot-ros/log/latest_build/`、`dobot-apps/log/latest_build/` |
| Nova5 の型・サービス生成と Native ビルド | `dobot-types/pdu/offset/`、`dobot-services/rpc/`、`dobot-rpc-build/CMakeCache.txt` |
| 起動と受信 | `recipes/<robot>-joint-trajectory-control/logs/` の Plant と Bridge の出力、端末2のログ、各端末の `ROS_DOMAIN_ID` |
