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
sudo apt install -y ros-jazzy-ros-base python3-colcon-common-extensions
```

3. ROS、Foundation、venv を有効にしていない Bash で、`hakoniwa-robot-arm` のルートから実行します。シェルの起動時に自動で setup を読み込む場合も、未設定の端末を使ってください。

```bash
robot=nova5  # fr5 または so101 も選択可能
./install.sh --robot "$robot" --ros2 jazzy --check
./install.sh --robot "$robot" --ros2 jazzy --headless --non-interactive
```

`--check` は通信や生成を行わず、ホストのツール、Jazzy のパッケージ、システム Python、出力先を確認します。表示された不足パッケージを追加して再実行してください。構築には GitHub と Python パッケージへのアクセスが必要です。`--headless` を外すと Viewer 付きになります。

`[OK] Installed` が表示されたら構築完了です。Workspace、Runtime、TCP Bridge、ROS、機種別の各 doctor と依存バージョンの照合が済んでいます。起動と動作確認は別工程です。`./test.sh --smoke` は standalone 専用です。

## 生成先と再実行

- 既定の作業先は `../work-ros2/<robot>`、ROS workspace はその下の `ros2/` です。変更する場合は実行前に `HAKONIWA_WORK_DIR` と、必要に応じて `HAKONIWA_ROS2_WS` を指定します。専用の空ディレクトリか同じ機種・作業先で作成したものを使ってください。
- Foundation の Python は `foundation/install/python`、ROS 用 venv は ROS workspace の `venv` にあります。後者は `/usr/bin/python3` から作成します。各ビルドに必要な setup は子プロセス内で読み込みます。
- [共通依存の選択と再実行](../host-standalone/installer.md#生成先と再実行)に加え、[ROS 用の固定版](../../../tools/dobot/versions.json)を作業先の `sources/<robot>/ros2/` に取得します。ROS 用 Endpoint は Foundation と別にビルドします。成功時の `standalone-versions.json` には `ros2` と `repositories` 内の `ros2/` 付きの依存が追加されます。
- 再構築前にシミュレータを停止してください。生成した Launcher と binding は毎回作り直します。手動設定は別の場所に保管してください。依存の SHA 不一致やローカル変更で停止した場合は、既存のソースを残して新しい作業先・ROS workspace を選べます。

## 起動と受信の確認

1台ずつ実行します。以下は既定の作業先の例です。各端末で同じ機種を選び、生成先を変更した場合は profile のパスを読み替えてください。

**端末1** で Native 環境を開きます。

```bash
export robot=nova5
source "../work-ros2/$robot/profiles/activate-host-hako.bash"
```

起動したシェルで Robot Arm のルートに移動し、Launcher を起動します。

```bash
cd "$ARM_PACK"
python "tools/recipe/$robot.py" start
python "tools/recipe/$robot.py" status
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

**端末3** で1件受信し、機種に対応する6関節の名前を確認します。

```bash
robot=nova5
export ROS_DOMAIN_ID=73 ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST
source "../work-ros2/$robot/profiles/activate-host-ros-monitor.bash"
topic=/joint_states
if [[ $robot == nova5 ]]; then topic=/joint_states_robot; fi
ros2 topic echo --once --qos-reliability best_effort "$topic" sensor_msgs/msg/JointState
```

端末2で Ctrl+C を押し、端末1で停止します。

```bash
python "tools/recipe/$robot.py" stop
python "tools/recipe/$robot.py" status
```

## エラーの調査

まず `error:` の工程と直前のコマンド出力を確認します。以下のパスは作業先からの相対パスです。

| 工程 | 確認先 |
| --- | --- |
| ROS workspace | `$HAKONIWA_ROS2_WS/log/latest_build/`、`ros-workspace.json` |
| Nova5 の公式パッケージとサンプル | `dobot-ros/log/latest_build/`、`dobot-apps/log/latest_build/` |
| Nova5 の型・サービス生成と Native ビルド | `dobot-types/pdu/offset/`、`dobot-services/rpc/`、`dobot-rpc-build/CMakeCache.txt` |
| 起動と受信 | `recipes/<robot>-joint-trajectory-control/logs/` の Plant と Bridge の出力、端末2のログ、各端末の `ROS_DOMAIN_ID` |
