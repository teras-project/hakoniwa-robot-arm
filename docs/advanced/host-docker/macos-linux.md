# macOS・Linux の仮想アームと Docker の ROS 2 を接続する

- Nova5・FR5・SO-101 は [`tools/desktop.py` で自動構築・動作試験](#自動構築と仮想アームの試験実験版)ができます。
- Nova5 を手動構築する場合は [準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止) の順に進みます。

## 自動構築と仮想アームの試験（実験版）

Apple Silicon Mac または Ubuntu 24.04 で[単体構成の前提パッケージとリポジトリ](../../installation/standalone.md#1-ホストを準備する)を用意し、Mac では Docker Desktop、Ubuntu ではローカルの Docker Engine を起動します。ホストの ROS 2 は不要です。`install` は Jazzy のイメージも作成します。通常の端末でリポジトリ直下から実行してください。

```bash
robot=nova5  # fr5 または so101 も指定可能
python3.12 -I tools/desktop.py install --robot "$robot" --headless
python3.12 -I tools/desktop.py test --robot "$robot"
```

同じ install コマンドで再構築できます。ホストは `../work-desktop/<robot>`、Jazzy のビルド先は機種別の Docker volume（コンテナ内の `/work`）です。ソースは `/arm`、ホストの TCP 設定は `/work/recipes/<robot>-joint-trajectory-control/config/ros2-tcp` に読み取り専用でマウントします。Nova5 では生成された型とサービス設定をホストにコピーし、Foundation に接続する Native RPC と Dobot Asset をビルドします。Mac では Docker Desktop のファイル共有設定でリポジトリと作業先を許可してください。

test は起動、操作、JointState の確認、停止まで実行します。Viewer を使う場合は端末 A で次を実行します。

```bash
python3.12 -I tools/desktop.py install --robot nova5
python3.12 -I tools/desktop.py start --robot nova5
```

端末 B で `python3.12 -I tools/desktop.py control --robot nova5` を実行すると、専用コンテナ内で Bridge と操作ノードを起動します。Nova5 は仮想 Dobot サービス、FR5・SO-101 は軌道 topic を使います。操作が終了するとコンテナは削除されます。端末 A で `python3.12 -I tools/desktop.py status --robot nova5`、続いて `python3.12 -I tools/desktop.py stop --robot nova5` を実行してください。

自動手順は操作用コンテナを `--network none` で起動し、両側の loopback 間で TCP 54001 と Nova5 用 54020 を Docker の標準入出力経由で中継します。ポート公開や実機ドライバは不要です。手動手順の接続設定を混在させないでください。CI は Ubuntu ホストと Linux コンテナで3機種を試験します。Apple Silicon 実機の Docker Desktop と Viewer は未検証です。

## 準備

この手順は Jazzy 用です。Ubuntu 22.04 のホストで直接 Humble を使う場合は [ROS 2 用インストーラ](../../installation/ros2.md#ubuntu-2204humble)を参照してください。

以下は Nova5 の手動手順です。自動構築の作業先や接続設定と混在させないでください。

Nova5 RuntimeとMuJoCo ViewerをHost、Dobot 公式サービス用 ROS 2 Bridge、monitor、controlをDocker Containerで実行する準備手順です。macOS＋ROS 2 Jazzyを主な対象とします。実機を使わず、箱庭で公式デモを確認します。公式 Dobot ソースとメッセージは[ビルド手順](#ビルド)で準備します。

| 端末 | 実行場所・Python環境 |
| --- | --- |
| 通常のHost terminal | パッケージとDocker imageの準備。箱庭Workspaceは有効にしない。 |
| `host-hako` | Hostの箱庭Workspace。初回のFoundation構築はCPython 3.12、構築後はFoundationの`python`を使用。 |
| DockerのROS 2端末 | Container内のROS 2専用環境。箱庭Workspaceには入らない。 |

コードブロックは[手順の読み方](../../development/manual-build.md#コードブロックと端末の読み方)に従い、シェルが切り替わるコマンドは単独で実行します。

[ホストの準備](../../development/host-setup.md)の手順1〜5で Foundation と Nova5 のモデルを用意し、`host-hako` は開いたままにします。別の通常端末で `docker --version` を確認します。ホストに ROS 2 は不要です。

### ROS 2 Docker imageを作成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。以後`docker-run`端末として使用する。 |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 起動済みDocker Engine／Docker Desktopと、本リポジトリのDockerfile |
| この作業のゴール | `hakoniwa-arm-dev:jazzy` imageが生成される。 |

新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してから実行します。

実行するコマンド（通常のHost terminal）:
```bash
bash docker/create-docker-image.bash jazzy
docker image inspect hakoniwa-arm-dev:jazzy --format '{{.RepoTags}}'
```

最後のコマンドに`hakoniwa-arm-dev:jazzy`が表示されればOKです。

次は[host+dockerビルド](#ビルド)へ進んでください。

## ビルド

[host+dockerセットアップ](#準備)の完了が前提です。基本経路は Dobot 仮想サービスです。Host の箱庭workは`../work-host`、Container の Dobot / ROS 生成物も同じ Host mount の `/workspace/work-host` に置きます（旧 `/workspace/ros2-work-<distro>` の生成物はこの経路では使用しません）。

`host-hako`ではFoundationの`python`、通常のHost terminalではDocker CLI、`docker-ros-bridge`ではROS 2のシステムPythonと専用venvを使用します。端末を切り替えるときは新しいプロンプトを確認してから次のコマンドを実行してください。

### 1. Host側のROS 2連携構成を生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | Forge済み`nova5.contact.xml`と、接続先となるDocker環境 |
| この作業のゴール | ROS 2用Launcher、TCP設定、`binding.json`が`../work-host`へ生成される。 |

macOS Docker Desktopで実行するコマンド（`host-hako`）:

```bash
HAKONIWA_ROS2_TCP_HOST=host.docker.internal \
python tools/recipe/nova5.py configure \
  --ros2-tcp --environment --realtime-sync-cycle-msec 50
```

Linux HostでDockerのhost networkを使用する場合のコマンド（`host-hako`、macOSでは実行しない）:

```bash
HAKONIWA_ROS2_TCP_HOST=127.0.0.1 \
python tools/recipe/nova5.py configure \
  --ros2-tcp --environment --realtime-sync-cycle-msec 50
```

画面のないHostでは、選択したコマンドへ`--headless`を追加します。`Launcher`の出力先が表示され、`ROS 2 TCP`が`enabled`ならOKです。`error:`で終了した場合はNGです。

### 2. Host側Nova5 Runtimeをbuildする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 前段で生成したLauncherと、Forge済み`nova5.contact.xml` |
| この作業のゴール | `robot-arm-hakoniwa-asset`が`../work-host`へ生成される。 |

実行するコマンド（`host-hako`、Viewerを使用する場合）:

```bash
python tools/recipe/nova5.py build
```

画面のないHostでは`python tools/recipe/nova5.py build --headless`へ置き換えます。この通常 Asset のビルドは、同じ build ディレクトリに以前の Dobot 専用設定が残っていても、Dobot 用 PDU 型を要求しません。Dobot 専用 Asset は手順5で別途ビルドします。続けて成果物と設定を確認します。

実行する確認コマンド（`host-hako`）:
```bash
ls -l ../work-host/recipes/nova5-joint-trajectory-control/build/bin/robot-arm-hakoniwa-asset
python tools/recipe/ros2_tcp.py doctor --robot nova5
python tools/recipe/nova5.py doctor
```

実行ファイルが表示され、doctorの全項目が`[OK]`ならHost側は完了です。

### 3. ROS 2 Containerを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | セットアップで用意した通常Host terminal。このコマンド後、Container shellを`docker-ros-bridge`として維持する。 |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | `hakoniwa-arm-dev:jazzy` imageと、生成済み`../work-host/.../ros2-tcp` |
| この作業のゴール | TCP設定をread-only mountしたROS 2 Containerが起動する。 |

通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してください。次のコマンドでContainer shellが開くため、このブロックだけを実行してプロンプトを待ちます。

実行するコマンド（通常のHost terminal）:
```bash
HAKONIWA_DOCKER_GUI=off \
HAKONIWA_ROS2_TCP_CONFIG=../work-host/recipes/nova5-joint-trajectory-control/config/ros2-tcp \
HAKONIWA_DOCKER_WORK_DIR=/workspace/work-host \
bash docker/run.bash jazzy
```

起動ログに次の内容が表示され、Container shellが開けばOKです。

```text
Mount: ... -> /workspace
Container: hakoniwa-arm-dev-jazzy; ...
GUI: off; DISPLAY: disabled
Workdir: /workspace/work-host; Foundation mmap: tmpfs
```

この構成では `HAKONIWA_WORK_DIR=/workspace/work-host`、`HAKONIWA_ROS2_WS=/workspace/work-host/ros2` になります。このshellを終了するとContainerも削除されるため、以後`docker-ros-bridge`端末として最後まで開いたままにします。

### 4. Dobot / ROS サービスとサンプルを build する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 手順3の`docker/run.bash`で開いた同じContainer shell（`docker-ros-bridge`）。 |
| 実行ディレクトリ | 最初はContainer内の`hakoniwa-business-pack`リポジトリルート。手順4.1で`hakoniwa-robot-arm`へ移動する。 |
| この作業の入力成果物 | 起動中のContainerと、共有 mount `/workspace/work-host` |
| この作業のゴール | 公式メッセージ・demo、ROS Service Bridge、Dobot サンプルが実行可能になる。 |

以下はすべて、手順3で開いた同じContainer shellで実行します。新しいHost terminalを開いたり、追加attachしたりする必要はありません。`docker-ros-bridge`はこの端末の役割名であり、ROS 2 Bridgeのプロセスはまだ起動しません。Bridgeの起動は次の[起動・動作確認](#起動と停止)で行います。

コードブロックを1つずつ実行し、各段階の成功条件を確認してから次へ進んでください。buildに失敗した場合は、その段階で止めて原因を解消します。

#### 4.1 作業ディレクトリを確認する

Containerのプロンプトが表示されてから、初期ディレクトリの`hakoniwa-business-pack`からRobot Arm repositoryへ移動します。

実行するコマンド（`docker-ros-bridge`）:
```bash
cd ../hakoniwa-robot-arm
pwd
```

`pwd`の結果が`/workspace/hakoniwa-robot-arm`ならOKです。以降は同じディレクトリで実行します。

#### 4.2 Dobot / ROS workspace とサービス binding を build する

まず、`docker-ros-bridge` で次の設定を行ってください。macOS Docker Desktop では Host の RPC TCP 54020 に `host.docker.internal` で接続します。Linux Host の `docker/run.bash` 既定 host network では `DOBOT_RPC_ADDRESS=127.0.0.1` に変更します。

実行する設定コマンド（`docker-ros-bridge`）:
```bash
export DOBOT_WORK=/workspace/work-host
export ROS_DISTRO=jazzy
export DOBOT_RPC_ADDRESS=host.docker.internal
```

次に、**同じ `docker-ros-bridge` 端末で**[Dobot 共通ビルド手順](../../development/dobot-build.md)の **1 → 2 だけ**を順に実行してください。共通手順3は Container では実行せず、このページの手順5で Host に戻って行います。公式 checkout と成果物は Host と共有されるため、Native 側でも読めます。

共通手順1・2の完了後、生成結果で `dobot_demo demo` と `hakoniwa_dobot configure` が表示され、次の成果物がすべて存在することを確認します。

実行する確認コマンド（`docker-ros-bridge`。共通手順1・2の完了後）:
```bash
ls -l "$DOBOT_WORK/dobot-ros/install/setup.bash" \
  "$DOBOT_WORK/dobot-apps/install/setup.bash" \
  "$DOBOT_WORK/dobot-types/pdu/types/dobot_msgs_v4_msgs/pdu_cpptype_conv_ServoJRequestPacket.hpp" \
  "$DOBOT_WORK/dobot-services/dobot-services.json" \
  "$DOBOT_WORK/dobot-services/rpc/endpoints/dobot_virtual.json"
```

一つでも見つからなければ手順5へ進まず、共通手順1・2の失敗を解消してください。Docker Desktop 側の Host Firewall で TCP 54020 を使用できることも確認してください。

### 5. Host Native RPC / Asset をビルドし Launcher を切り替える

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Host 側の `host-hako`。手順1・2で使った端末へ戻る。`docker-ros-bridge` では実行しない。 |
| 実行ディレクトリ | Host 上の `hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 手順4.2で共通手順1・2を完了して生成した `dobot-types` とサービス binding、Host 側の Foundation |
| この作業のゴール | Host の Native RPC / Dobot Asset をビルドし、Launcher を切り替える。 |

手順4.2の完了後、**Host の `host-hako` に戻り**ます。端末を閉じていた場合は[ホストの準備の手順2](../../development/host-setup.md#2-host-hako端末を開く)に従って開き直してください。Host 上の Robot Arm repository root にいることを確認し、まず次の設定を行ってください。

実行する設定コマンド（Host の `host-hako`）:
```bash
export DOBOT_WORK="$(realpath ../work-host)"
test -d "$DOBOT_WORK/foundation/install/include"
```

`test -d` が成功しなければ先へ進まず、Host 側の Foundation と `DOBOT_WORK` を確認してください。次に、**同じ `host-hako` 端末で**[共通ビルド手順3](../../development/dobot-build.md#3-native-端末rpc-を-foundation-に接続し専用-asset-を作る)を実行してください。手順5は共通手順3の準備と実行であり、その前に別途行うビルドではありません。Container の ROS shell に Foundation を source しないでください。

共通手順3の完了後に `robot-arm-dobot-asset` と Launcher backup を確認してください。Container は終了せず `docker-ros-bridge` として維持します。Host と Container の絶対パスが違うため、Host の Launcher に `/workspace/...` を書き込まないでください。

次は[host+docker起動・動作確認](#起動と停止)へ進んでください。

## 起動と停止

[host+dockerビルド](#ビルド)の完了が前提です。基本経路は Dobot 仮想サービスです。動作確認では4端末を使用します。

各`docker-ros-*`端末はContainer内のROS 2環境です。通常のHost terminalからattachした後、Containerのプロンプトが表示されたことを確認してからContainer側のコマンドを実行してください。

| 端末 | 実行するもの | 維持する状態 |
| --- | --- | --- |
| `host-hako` | Nova5 Runtime、MuJoCo Viewer、Host TCP Bridge | `RUNNING` |
| `docker-ros-bridge` | Dobot service / topic launch。`docker/run.bash`で開いたContainer shell | 起動したまま |
| `docker-ros-monitor` | `/joint_states_robot` の monitor。追加attach shell | 受信したまま |
| `docker-ros-control` | Dobot 公式サービスによる dry-run / 小動作。追加attach shell | 実行後に終了 |

### 1. Host側Nova5を起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | Dobot に適用済み Launcher、build済み専用 Asset、Host TCP Bridge 設定 |
| この作業のゴール | Nova5 Runtime、Viewer、Host TCP Bridgeが`RUNNING`になる。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py doctor
python tools/recipe/nova5.py start
python tools/recipe/nova5.py status
```

doctorの全項目が`[OK]`で、statusが`RUNNING`ならOKです。Viewerありの場合は、Host画面にNova5と周辺環境が表示されることも確認します。

### 2. Dobot サービスと状態 topic を起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-ros-bridge` |
| 実行ディレクトリ | Container内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | build済みROS 2 Bridgeと、Containerへmount済みの`binding.json` |
| この作業のゴール | ROS 2 Bridgeが起動し、Host TCP Bridgeへの接続を維持する。 |

実行するコマンド（`docker-ros-bridge`）:
```bash
export DOBOT_WORK=/workspace/work-host
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 launch hakoniwa_dobot dobot.launch.py \
  service_binding:="$DOBOT_WORK/dobot-services/dobot-services.json" \
  offset_dir:="$DOBOT_WORK/dobot-types/pdu/offset" \
  rpc_output:="$DOBOT_WORK/dobot-services/rpc" \
  topic_binding:="$HAKONIWA_ROS_BINDING"
```

service と topic の両 binding が有効になり、Bridge が終了せず動作を継続すればOKです。

### 3. JointStateを観察する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。この操作後のattach shellが`docker-ros-monitor`になる。 |
| 実行ディレクトリ | Host上の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のContainer、Runtime、ROS 2 Bridge、build済みサンプル |
| この作業のゴール | `/joint_states_robot`から6関節の状態を約1 Hzで表示する。 |

新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認します。次のブロックだけを実行します。

実行するコマンド（通常のHost terminal。Containerに入る）:
```bash
bash docker/attach.bash jazzy
```

Containerのプロンプトが出てから、次を実行します。

実行するコマンド（`docker-ros-monitor`）:
```bash
cd ../hakoniwa-robot-arm
export DOBOT_WORK=/workspace/work-host
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 topic info /joint_states_robot
ros2 run hakoniwa_arm_samples monitor
```

6関節の値が繰り返し表示されればOKです。この端末は開いたままにします。

### 4. Dobot サービスを確認し小動作を実行する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | さらに新しい通常Host terminal。この操作後のattach shellが`docker-ros-control`になる。 |
| 実行ディレクトリ | Host上の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のRuntimeとROS 2 Bridge、受信中のmonitor |
| この作業のゴール | `GetAngle` と dry-run で目標を点検し、明示的な小動作を Viewer / monitor で確認する。 |

さらに新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認します。次のブロックだけを実行します。

実行するコマンド（通常のHost terminal。Containerに入る）:
```bash
bash docker/attach.bash jazzy
```

Containerのプロンプトが出てから、次を実行します。`hakoniwa_arm_samples control` と公式 `dobot_demo demo` はどちらも `/dobot_bringup_ros2/srv/*` を呼び、箱庭専用の宛先には固定されていません。dry-run は `GetAngle` だけですが、同じ ROS domain に実機 driver の同名サービスがあると実機の角度を読む可能性があります。`--execute` は実機へ動作指令が届き得ます。**この手順では実機 driver を停止するか別の ROS domain に分離し、`virtual` のサービスだけがこの名前を提供する状態を確認してから進んでください。** [安全上の警告](../../reference/dobot-services.md)も参照してください。

実行するコマンド（`docker-ros-control`）:
```bash
cd ../hakoniwa-robot-arm
export DOBOT_WORK=/workspace/work-host
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 service type /dobot_bringup_ros2/srv/GetAngle
ros2 service call /dobot_bringup_ros2/srv/GetAngle dobot_msgs_v4/srv/GetAngle '{}'
ros2 run hakoniwa_arm_samples control
```

dry-run で目標 J1 +3° を点検してから、同じ `docker-ros-control` 端末で実行します。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 run hakoniwa_arm_samples control --execute --delta-deg 3
```

monitor と Viewer で位置の変化を確認します。続いて箱庭だけで公式デモを実行します。50° の絶対移動を含むため、[安全上の警告](../../reference/dobot-services.md)を先に読み、同じ ROS domain に同名サービスを出す実機 driver がいないことを再確認してください。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 run dobot_demo demo
```

Viewer と monitor で連続する移動を確認します。

### 5. 終了する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-ros-control`、`docker-ros-monitor`、`docker-ros-bridge`、最後に`host-hako` |
| 実行ディレクトリ | `host-hako`では`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 動作確認済みで起動中の全process |
| この作業のゴール | ROS 2 process、Nova5 Runtime、Containerがすべて終了する。 |

先に `docker-ros-control` 端末で次のコマンドを実行します。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 service call /dobot_bringup_ros2/srv/DisableRobot dobot_msgs_v4/srv/DisableRobot '{}'
```

その後、monitor と launch を Ctrl+C で停止します。`host-hako`でRuntimeを停止します。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`TERMINATED`を確認した後、attach shellを`exit`し、最後に`docker-ros-bridge`を`exit`します。成果物は Host の `../work-host` に残ります。
