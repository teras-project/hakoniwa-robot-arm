# Ubuntu で Nova5 と ROS 2 Jazzy を手動構築する

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

> [手動構築](README.md)を選んだ場合の手順です。通常の導入は[インストーラ](../installation/ros2.md)、導入後の操作は [Jazzy の操作手順](../operation/ros2.md)を使います。

Nova5 Runtime、MuJoCo Viewer、Dobot 公式サービスに接続する ROS 2 Bridge と sample node を同じ Ubuntu Host 上で実行する準備手順です。Ubuntu 24.04／ROS 2 Jazzy を使用します。Ubuntu 22.04／Humble の Dobot 経路は現時点で[対応待ち](dobot-build.md)です。ROS launch の既定は箱庭で、実機の `real`／`both` は箱庭確認後の[追加手順](../advanced/real-robot.md)で扱います。公式 Dobot ソースとメッセージは[ビルド手順](#ビルド)で取得・生成します。

| 端末 | 実行場所・Python環境 |
| --- | --- |
| 通常のHost terminal | パッケージの準備。箱庭Workspaceは有効にしない。 |
| `host-hako` | Foundation／Forge／Runtime用。初回のFoundation構築はCPython 3.12、構築後はFoundationの`python`を使用。 |
| `host-ros-*` | ROS 2用の別端末。箱庭Workspaceには入らず、ROS 2のシステムPythonと専用venvを使用。 |

コードブロックと端末切替は[手順の読み方](manual-build.md#コードブロックと端末の読み方)を参照してください。

各手順の直後に正常時の出力例とNG条件を示します。実際のログを照合し、NG条件に該当した場合はその段階で止めてください。

[Ubuntu の ROS 2 リポジトリ設定と Jazzy の導入](../installation/ros2.md#ホストの準備と構築)を参照し、OS パッケージだけを準備します。通常の端末で ROS 2 と colcon を確認してください。

```bash
sudo apt install -y python3-venv python3-pip
ls -l /opt/ros/jazzy/setup.bash
/usr/bin/python3 -m colcon --help
```

設定ファイルとヘルプが表示されたら、[ホストの準備](host-setup.md)の手順1〜5で Foundation と Nova5 のモデルを用意します。`host-hako` では ROS の設定を読み込まず、開いたままビルドに進みます。

## ビルド

[Host ROS 2連携セットアップ](#準備)でNova5 MJCFを生成してから実行します。**基本経路は Dobot 仮想サービス**です。`real`／`both` は実機接続の発展構成です。

`host-hako`ではFoundationの`python`でRuntimeをbuildします。ROS 2のbuildは別の通常Host terminalで`host-ros-build` profileを有効にし、システムの`/usr/bin/python3`を使用します。両環境を同じ端末で有効にしないでください。

### 1. ROS 2連携用Launcherを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | `../work-host/model-forge/nova5/install/nova5.contact.xml` |
| この作業のゴール | ROS 2用Launcher、binding、4種類のROS端末profileが`../work-host`へ生成される。 |

`--ros2-tcp`を付けることで、ROS 2用Launcher、binding、4種類のROS端末profileを生成します。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py configure \
  --ros2-tcp --environment --realtime-sync-cycle-msec 50

ls -l ../work-host/profiles/activate-host-ros-build.bash
ls -l ../work-host/recipes/nova5-joint-trajectory-control/config/ros2-tcp/ros/binding.json
```

`Profiles`に`activate-host-ros-build.bash`などが表示され、`ROS 2 TCP`が`enabled`で、profileとbindingの両方の出力先が確認できればOKです。`No such file or directory`なら先へ進まず、この手順の`configure --ros2-tcp`を再実行します。

### 2. Nova5 Runtimeをbuildする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 前段で生成した`launcher.json`と、Forge済みの`nova5.contact.xml` |
| この作業のゴール | MuJoCo上でNova5を動かす`robot-arm-hakoniwa-asset`が生成される。 |

MuJoCo Viewerを使用する通常ビルドです。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py build
ls -l ../work-host/recipes/nova5-joint-trajectory-control/build/bin/robot-arm-hakoniwa-asset
```

画面のないHostやCIでは、最初のコマンドだけ`build --headless`へ置き換えます。最後の`ls`で`robot-arm-hakoniwa-asset`が表示されればOK、`No such file or directory`ならNGです。

ROS 2 と Dobot の成果物は次の手順3で用意します。

### 3. Dobot の ROS / Native 環境をビルドする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。この作業で`host-ros-build`になる。`host-hako`では実行しない。 |
| 実行ディレクトリ | cloneした`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 手順1で生成した`activate-host-ros-build.bash`と、手順2でbuildしたNova5 Runtime |
| この作業のゴール | 公式 `.srv` と demo、Service Bridge / PDU-RPC、Dobot 型・サービス binding が `../work-host` に生成される。 |

手順1の`ls`で`activate-host-ros-build.bash`が表示されたことを確認してください。未確認の場合は手順1へ戻ります。ROS 端末と箱庭 Native 端末は**分離**します。

新しい通常Host terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してから実行します。

実行する確認コマンド（通常のHost terminal）:
```bash
ls -l ../work-host/profiles/activate-host-ros-build.bash
```

profileのファイル情報が表示されれば続けます。`No such file or directory`ならprofileをsourceせず、手順1へ戻ります。

まず次の設定を行ってください。

実行する設定コマンド（`host-ros-build`にする通常のHost terminal）:
```bash
source ../work-host/profiles/activate-host-ros-build.bash

export DOBOT_WORK="$(realpath ../work-host)"
export ROS_DISTRO=jazzy
source "/opt/ros/$ROS_DISTRO/setup.bash"
export DOBOT_RPC_ADDRESS=127.0.0.1
```

Ubuntu 22.04／Humble の Dobot 経路は[対応待ち](dobot-build.md)のため、この手順では `ROS_DISTRO=humble` に置き換えないでください。ROS profile による `ROS_DOMAIN_ID` は既定 73 です。

次に、**同じ `host-ros-build` 端末で**[Dobot 共通ビルド手順](dobot-build.md)の **1 → 2** を順に実行してください。共通手順3はこの端末では実行せず、手順4で `host-hako` に戻って行います。共通手順1・2の完了後、次を確認します。

実行する確認コマンド（`host-ros-build`。共通手順1・2の完了後）:
```bash
/usr/bin/python3 tools/recipe/ros2_workspace.py doctor --workdir "$DOBOT_WORK/ros2"
```

生成されるファイルの配置と、`ros2 run`からEndpoint共有ライブラリ、TCP、箱庭Runtimeまでの接続関係は、[ROS 2 Bridge基盤環境の成果物と接続関係](../design/ros2-bridge-environment.md)を参照してください。

### 4. Native PDU-RPC と Dobot Asset をビルドし Launcher を切り替える

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako`（ROS 端末ではない） |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 前段の生成型・Native サービス設定と、Nova5 Runtime の既存 CMake build |
| この作業のゴール | `robot-arm-dobot-asset` が生成され、Launcher が公式サービスを受ける専用 Asset に切り替わる。 |

手順3の完了後、`host-ros-build` 端末ではなく、手順1・2で使用した `host-hako` 端末に戻ります。端末を閉じていた場合は[ホストの準備の手順2](host-setup.md#2-host-hako端末を開く)に従って開き直してください。プロンプトが `(host-hako) (hako)` であることを確認します。`(venv) (host-ros-build)` のままでは実行しません。`hakoniwa-robot-arm` の repository root へ移動し、`pwd` で確認してから、まず次の設定を行ってください。

実行する設定コマンド（`host-hako`）:
```bash
export DOBOT_WORK="$(realpath ../work-host)"
test -d "$DOBOT_WORK/foundation/install/include"
```

`test -d` が成功しなければ先へ進まず、Foundation と `DOBOT_WORK` を確認してください。次に、**同じ `host-hako` 端末で**[Dobot 共通ビルド手順3](dobot-build.md#3-native-端末rpc-を-foundation-に接続し専用-asset-を作る)を実行してください。手順4は共通手順3の準備と実行であり、その前に別途行うビルドではありません。

共通手順3の CMake と `adapt_launcher.py` の成功、`launcher.pre-dobot.json` の生成を確認してください。`nova5.py configure` を再実行した場合は Launcher 適用をやり直します。

実機 driver はこの箱庭用ビルドには含めません。箱庭での確認後、実機へ進む場合だけ[実機追加手順](../advanced/real-robot.md)でビルドします。

### 応用：独自ROS 2 nodeを追加する

まず[Host ROS 2連携の起動・動作確認](#起動と停止)で virtual の状態と安全な小動作を確認してください。

標準動作確認の完了後、この基盤環境を利用して独自packageを作成できます。手順は[独自ROS 2 nodeの作成とbuild](../examples/custom-ros2-nodes.md)を参照してください。

## 起動と停止

[Host ROS 2連携ビルド](#ビルド)の完了が前提です。基本経路は Dobot 仮想サービスです。この構成では4端末を同時に使用します。

`host-hako`はFoundationの`python`を使用します。各`host-ros-*`端末は別の通常Host terminalから開始し、それぞれのprofileでROS 2環境を有効にします。`host-hako`の中からROS 2 profileを読み込まないでください。

| 端末 | 実行するもの | 維持する状態 |
| --- | --- | --- |
| `host-hako` | Nova5 Runtime、MuJoCo Viewer、Host TCP Bridge | `RUNNING` |
| `host-ros-bridge` | Dobot Service Bridge と JointState topic Bridge をまとめる ROS launch | 起動したまま |
| `host-ros-monitor` | `/joint_states_robot` の monitor | 受信したまま |
| `host-ros-control` | Dobot 公式サービスによる dry-run / 安全な小動作 | 実行後に終了 |

### 1. RuntimeとHost TCP Bridgeを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | Dobot 用に適用済みの`launcher.json`、build済み`robot-arm-dobot-asset`、生成済みROS service / topic binding |
| この作業のゴール | Nova5 Runtime、Viewer、Host TCP Bridgeが`RUNNING`になる。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py doctor
python tools/recipe/nova5.py start
python tools/recipe/nova5.py status
```

doctorの全項目が`[OK]`で、start後に`Nova5 demo is running in the background.`、statusに`RUNNING`が表示されれば次へ進みます。このLauncherがHost TCP Bridgeを起動するため、`ros2_tcp.py start-host`を別途実行しません。

### 2. Dobot サービスと状態 topic を起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。profile適用後は`host-ros-bridge`。 |
| 実行ディレクトリ | cloneした`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | build済みROS 2 workspace、`activate-host-ros-bridge.bash`、生成済み`binding.json` |
| この作業のゴール | Dobot サービスと `/joint_states_robot` が使える。 |

新しい通常Host terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してから実行します。

実行する確認コマンド（通常のHost terminal）:
```bash
ls -l ../work-host/profiles/activate-host-ros-bridge.bash
```

profileのファイル情報が表示されれば続けます。`No such file or directory`なら実行を止め、[ROS 2連携用configure](#1-ros-2連携用launcherを生成する)へ戻ります。

実行するコマンド（`host-ros-bridge`にする通常のHost terminal）:
```bash
source ../work-host/profiles/activate-host-ros-bridge.bash
export DOBOT_WORK="$(realpath ../work-host)"
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 launch hakoniwa_dobot dobot.launch.py \
  service_binding:="$DOBOT_WORK/dobot-services/dobot-services.json" \
  offset_dir:="$DOBOT_WORK/dobot-types/pdu/offset" \
  rpc_output:="$DOBOT_WORK/dobot-services/rpc" \
  topic_binding:="$DOBOT_WORK/recipes/nova5-joint-trajectory-control/config/ros2-tcp/ros/binding.json"
```

この terminal を維持します。launch は PDU-RPC サービスと状態 topic binding の remap を同時に起動します。

### 3. JointStateを観察する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。profile適用後は`host-ros-monitor`。 |
| 実行ディレクトリ | cloneした`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 起動中のRuntimeとROS Bridge、`activate-host-ros-monitor.bash`、build済みのサンプル用ROS 2ワークスペース |
| この作業のゴール | `/joint_states_robot`から現在角度を継続受信する。 |

新しい通常Host terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してから実行します。

実行するコマンド（`host-ros-monitor`にする通常のHost terminal）:
```bash
source ../work-host/profiles/activate-host-ros-monitor.bash
export DOBOT_WORK="$(realpath ../work-host)"
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 topic info /joint_states_robot
ros2 run hakoniwa_arm_samples monitor
```

6関節の値が約1 Hzで表示されればOKです。数値は実行ごとに変わります。

`monitoring`だけで関節値が表示されない場合はNGです。このterminalは観察のため開いたままにします。

### 4. Dobot サービスを確認し小動作を実行する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。profile適用後は`host-ros-control`。 |
| 実行ディレクトリ | cloneした`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 起動中のRuntimeとROS Bridge、受信中のJointState monitor、`activate-host-ros-control.bash`、build済みのサンプル用ROS 2ワークスペース |
| この作業のゴール | `GetAngle` と dry-run で目標を点検し、明示的な小動作を Viewer / monitor で確認する。 |

新しい通常Host terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してから実行します。`hakoniwa_arm_samples control` と公式 `dobot_demo demo` は同じ `/dobot_bringup_ros2/srv/*` を呼び、箱庭専用の宛先には固定されていません。dry-run の `GetAngle` も実機の同名サービスに届く可能性があり、`--execute` は実機を動かし得ます。**この箱庭手順では実機 driver を停止するか別の ROS domain に分離し、同名サービスの競合がないことを確認してから進んでください。** [操作と安全上の警告](../reference/dobot-services.md)を参照してください。

実行するコマンド（`host-ros-control`にする通常のHost terminal）:
```bash
source ../work-host/profiles/activate-host-ros-control.bash
export DOBOT_WORK="$(realpath ../work-host)"
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 service type /dobot_bringup_ros2/srv/GetAngle
ros2 service call /dobot_bringup_ros2/srv/GetAngle dobot_msgs_v4/srv/GetAngle '{}'
ros2 run hakoniwa_arm_samples control
```

dry-run で現在姿勢と J1 +3° の目標を確認してから、同じ `host-ros-control` 端末で小動作を実行します。

実行するコマンド（`host-ros-control`）:
```bash
ros2 run hakoniwa_arm_samples control --execute --delta-deg 3
```

Viewer と monitor の変化を確認します。続いて箱庭だけで公式デモを実行します。50° の絶対移動を含むため、[安全上の警告と API の制限](../reference/dobot-services.md)を先に読み、同じ ROS domain に同名サービスを出す実機 driver がいないことを再確認してください。

実行するコマンド（`host-ros-control`）:
```bash
ros2 run dobot_demo demo
```

Viewer と monitor で連続する移動を確認します。

### 5. 終了する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-ros-control`、`host-ros-monitor`、`host-ros-bridge`、最後に`host-hako` |
| 実行ディレクトリ | `host-hako`では`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 動作確認済みで`RUNNING`のNova5 Runtimeと、起動中のROS process |
| この作業のゴール | ROS processとNova5 Runtimeがすべて停止し、Runtimeの状態が`TERMINATED`になる。 |

先に `host-ros-control` 端末で次のコマンドを実行します。

実行するコマンド（`host-ros-control`）:
```bash
ros2 service call /dobot_bringup_ros2/srv/DisableRobot dobot_msgs_v4/srv/DisableRobot '{}'
```

monitor と launch を Ctrl+C で停止します。最後に `host-hako` で実行します。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`status`が`TERMINATED`を返せば終了完了です。

### 次の段階：実機でも動かす

箱庭の確認を完了した Ubuntu host-ros2 環境からのみ、[実機 driver の追加と `real`／`both` への切り替え](../advanced/real-robot.md)へ進みます。公式デモの50°絶対移動は実機へ送らないでください。
