# Docker 内で Nova5 と ROS 2 Jazzy を手動構築する

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

この手順は Jazzy 用です。Ubuntu 22.04 のホストで Humble を使う場合は [ROS 2 用インストーラ](../installation/ros2.md#ubuntu-2204humble)を参照してください。

> 対話操作向けの[手動構築](README.md)です。Linux の自動試験は [docker/arm.bash](../installation/docker.md) を使います。

Nova5 Runtime、MuJoCo、箱庭 Core、TCP Bridge、Dobot Service / topic Bridge、monitor、control を同じ Ubuntu Container 内で実行する準備手順です。実機を使わず、箱庭で公式デモを確認します。Host の Foundation や ROS 2 は使用しません。公式 Dobot ソースとメッセージは[ビルド手順](#ビルド)で準備します。

| 端末 | 実行場所・Python環境 |
| --- | --- |
| 通常のHost terminal | checkout、Docker image、Containerの起動。 |
| `docker-hako` | Container内の箱庭Workspace。初回のFoundation構築はCPython 3.12、構築後はFoundationの`python`を使用。 |
| `docker-ros-*` | 同じContainerの別のshell。箱庭Workspaceには入らず、ROS 2専用環境を使用。 |

端末が切り替わるコマンドは単独で実行します。[手順の読み方](manual-build.md#コードブロックと端末の読み方)も参照してください。

### 1. Hostの前提とDocker imageを準備する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 通常のHost terminal |
| 実行ディレクトリ | 利用者が選んだcheckout用ディレクトリから開始 |
| この作業の入力成果物 | GitとDocker Engine／Docker Desktopを使用できるHost |
| この作業のゴール | 2リポジトリが兄弟配置され、`hakoniwa-arm-dev:jazzy` imageが生成される。 |

通常のホスト端末で[手動構築用の2リポジトリ](manual-build.md#cloneと依存リポジトリ)を取得します。準備済みならその親ディレクトリに移動し、以下を実行します。

```bash
cd hakoniwa-robot-arm
```

新規・既存のcheckoutとも、通常のHost terminalで`hakoniwa-robot-arm`のrepository rootにいることを`pwd`で確認してから、次のimage作成コマンドを実行します。既存のcheckoutを使用する場合は、先にそのrepository rootへ移動してください。

実行するコマンド（通常のHost terminal。すべての利用者が実行）:
```bash
pwd
docker --version
bash docker/create-docker-image.bash jazzy
docker image inspect hakoniwa-arm-dev:jazzy --format '{{.RepoTags}}'
```

Dockerのversionと`hakoniwa-arm-dev:jazzy`が表示されればOKです。imageとContainerはHostのnative architectureを使用し、Apple Siliconではarm64として動作します。

### 2. Containerを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 前段の通常Host terminal。このコマンド後のContainer shellを維持する。 |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 作成済みDocker imageと、兄弟配置された2リポジトリ |
| この作業のゴール | Hostのcheckout用ディレクトリを`/workspace`へmountしたContainerが起動する。 |

macOS Docker Desktop、CI、画面のない環境ではheadless用として起動します。いずれか一方のブロックだけを実行し、Container shellのプロンプトを待ってください。

実行するコマンド（通常のHost terminal、headless）:
```bash
HAKONIWA_DOCKER_GUI=off bash docker/run.bash jazzy
```

Linux HostでX11 Viewerを使用する場合だけ、Host側で接続を許可してGUIを有効にします。このブロックはheadlessの代わりに実行します。

実行するコマンド（通常のHost terminal、X11）:
```bash
xhost +si:localuser:root
HAKONIWA_DOCKER_GUI=on bash docker/run.bash jazzy
```

起動ログに次の内容が表示され、Container shellが開けばOKです。

```text
Mount: ... -> /workspace
Container: hakoniwa-arm-dev-jazzy; ...
Workdir: /workspace/work-docker-jazzy; Foundation mmap: tmpfs
```

このshellを終了するとContainerが削除されるため、以後`docker-hako`端末として最後まで開いたままにします。

標準の生成先（参照用。コマンドではない）:

```text
箱庭work:         /workspace/work-docker-jazzy
Dobot / ROS成果物: /workspace/work-docker-jazzy/ros2
```

どちらもHostへmountしたcheckout用ディレクトリ内に残ります。`docker/run.bash` の `HAKONIWA_ROS2_WS` も `/workspace/work-docker-jazzy/ros2` を指します。ただし、`foundation/runtime/mmap`だけはContainer内tmpfsであり、Container終了時に破棄されます。

### 3. 箱庭Workspaceへ入る

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako` |
| 実行ディレクトリ | `run.bash`が開いたContainer内の`hakoniwa-business-pack`リポジトリルート |
| この作業の入力成果物 | `run.bash`が設定した`HAKONIWA_COMPOSER`と`HAKONIWA_WORK_DIR` |
| この作業のゴール | Container内でFoundation、Forge、Runtimeを操作する箱庭Workspaceが開く。 |

実行するコマンド（Container shell `docker-hako`。新しいプロンプトを確認してから）:
```bash
python3.12 tools/workspace.py enter --workdir "$HAKONIWA_WORK_DIR"
```

child shellのpromptに`(hako)`が付いてから、別の入力として`pwd`を実行してください。`hakoniwa-business-pack`のパスが表示されればOKです。箱庭Workspaceへ入った後も作業ディレクトリはそのリポジトリルートのままです。

### 4. FoundationとRuntime Recipeを準備する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako`の`(hako)` shell |
| 実行ディレクトリ | Container内の`hakoniwa-business-pack`リポジトリルート |
| この作業の入力成果物 | 前段で開いた箱庭Workspaceと、mount済みRobot Arm repository |
| この作業のゴール | FoundationとNova5 Runtime Recipeの依存が準備され、doctorが成功する。 |

実行するコマンド（`docker-hako`の`(hako)` shell）:
```bash
python3.12 tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml
python3.12 tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml

python tools/workspace.py doctor
python tools/recipe.py doctor \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml
```

`plan`に`Recipe plan:`が表示されれば、構築予定を確認できています。初回の`plan`では、まだ存在しないFoundation成果物が`MISSING`と表示されても正常です。`configure`後に実行する2つのdoctorで`[OK]`と`SATISFIED`が表示され、ここでは`[NG]`、`MISSING`、`error:`がなければOKです。

### 5. Nova5 MJCFを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako`の`(hako)` shell |
| 実行ディレクトリ | Container内の`hakoniwa-business-pack`リポジトリルートから開始 |
| この作業の入力成果物 | Nova5 Model Forge Recipeと、準備済みFoundation |
| この作業のゴール | `$HAKONIWA_WORK_DIR/model-forge/nova5/install/nova5.contact.xml`が生成される。 |

実行するコマンド（`docker-hako`の`(hako)` shell）:
```bash
python tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-model-forge.yaml
python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-model-forge.yaml

cd ../hakoniwa-robot-arm
python tools/recipe/nova5.py forge
ls -l "$HAKONIWA_WORK_DIR/model-forge/nova5/install/nova5.contact.xml"
```

最後の`ls`で`nova5.contact.xml`が表示されればOKです。

このコンテナは終了せず、続けてビルドします。

## ビルド

[docker-onlyセットアップ](#準備)の完了が前提です。基本経路は Dobot 仮想サービスです。箱庭workは`/workspace/work-docker-<distro>`、この構成の Dobot / ROS 成果物も同 work 内の `ros2` に置きます（旧 `/workspace/ros2-work-<distro>` は使用しません）。

`docker-hako`の`(hako)` shellではFoundationの`python`を使用し、ROS 2用の`docker-ros-build`は別のattach shellでシステムの`/usr/bin/python3`を使用します。

### 1. ROS 2連携用Launcherを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako`の`(hako)` shell |
| 実行ディレクトリ | Container内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | Forge済み`nova5.contact.xml`と、同じContainer内で動くROS 2 Bridge |
| この作業のゴール | ROS 2用Launcher、TCP設定、`binding.json`がContainer側workへ生成される。 |

macOS Docker Desktop、CI、画面のない環境で実行するコマンド（`docker-hako`、headless）:

```bash
HAKONIWA_ROS2_TCP_HOST=127.0.0.1 \
python tools/recipe/nova5.py configure \
  --headless --ros2-tcp --environment --realtime-sync-cycle-msec 50
```

Linux HostでX11 Viewerを有効にした場合だけ実行するコマンド（`docker-hako`。headlessブロックの代わり）:

```bash
HAKONIWA_ROS2_TCP_HOST=127.0.0.1 \
python tools/recipe/nova5.py configure \
  --ros2-tcp --environment --realtime-sync-cycle-msec 50
```

`ROS 2 TCP: enabled`が表示されればOKです。`error:`で終了した場合はNGです。

### 2. Nova5 Runtimeをbuildする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako`の`(hako)` shell |
| 実行ディレクトリ | Container内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 前段で生成したLauncherと、Forge済み`nova5.contact.xml` |
| この作業のゴール | `robot-arm-hakoniwa-asset`がContainer側workへ生成され、doctorが成功する。 |

実行するコマンド（`docker-hako`、headless構成）:

```bash
python tools/recipe/nova5.py build --headless
```

X11 Viewerを使用する構成では`python tools/recipe/nova5.py build`へ置き換えます。続けて確認します。

実行する確認コマンド（`docker-hako`）:
```bash
ls -l "$HAKONIWA_WORK_DIR/recipes/nova5-joint-trajectory-control/build/bin/robot-arm-hakoniwa-asset"
python tools/recipe/ros2_tcp.py doctor --robot nova5
python tools/recipe/nova5.py doctor
```

実行ファイルが表示され、doctorの全項目が`[OK]`ならOKです。

### 3. ROS 2 build端末を開く

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。この操作後のattach shellが`docker-ros-build`になる。 |
| 実行ディレクトリ | Host上の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のContainerと、distribution単位のROS 2成果物ディレクトリ |
| この作業のゴール | 箱庭Workspaceへ入っていないROS 2 build用attach shellが開く。 |

新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してください。次のブロックだけを実行してContainerのプロンプトを待ちます。

実行するコマンド（通常のHost terminal。Containerに入る）:
```bash
bash docker/attach.bash jazzy
```

Containerのプロンプトが出てから、次を実行します。

実行するコマンド（`docker-ros-build`）:
```bash
cd ../hakoniwa-robot-arm
pwd
echo "$HAKONIWA_WORK_DIR"
```

`attach.bash`はContainer内の`hakoniwa-business-pack`リポジトリルートを開くため、Container側のブロックでRobot Arm repositoryへ移動します。`pwd`の末尾が`hakoniwa-robot-arm`で、`echo "$HAKONIWA_WORK_DIR"`に`/workspace/work-docker-jazzy`が表示されればOKです。

### 4. Dobot / ROS workspace とサービス binding を build する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-ros-build` |
| 実行ディレクトリ | Container内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のContainerと、configure済みTCP設定 |
| この作業のゴール | 公式メッセージ・demo、Service Bridge、サンプルと binding が実行可能になる。 |

まず `docker-ros-build` で次の設定を行ってください。Docker が同じ Container のため RPC 接続先は localhost です。

実行する設定コマンド（`docker-ros-build`）:
```bash
export DOBOT_WORK="$HAKONIWA_WORK_DIR"
export ROS_DISTRO=jazzy
export DOBOT_RPC_ADDRESS=127.0.0.1
```

次に、**同じ `docker-ros-build` 端末で**[Dobot 共通ビルド手順](dobot-build.md)の **1 → 2** を順に実行してください。共通手順3はここでは実行せず、手順5で `docker-hako` に戻って行います。`dobot_demo demo` と `hakoniwa_dobot configure` が表示され、service / endpoint JSON が存在すればOKです。

### 5. Native RPC / Asset をビルドし Launcher を切り替える

手順4の完了後、`docker-hako` の `(hako)` shell に戻り、Robot Arm ルートでまず次の設定を行ってください。

実行する設定コマンド（`docker-hako`）:
```bash
export DOBOT_WORK="$HAKONIWA_WORK_DIR"
test -d "$DOBOT_WORK/foundation/install/include"
```

`test -d` が成功しなければ先へ進まず、Foundation と `DOBOT_WORK` を確認してください。次に、**同じ `docker-hako` 端末で**[共通ビルド手順3](dobot-build.md#3-native-端末rpc-を-foundation-に接続し専用-asset-を作る)を実行してください。

`robot-arm-dobot-asset` と Launcher backup を確認してください。`docker-ros-build` は `exit` して構いませんが、`docker-hako` と Container は終了しないでください。

次は[docker-only起動・動作確認](#起動と停止)へ進んでください。

## 起動と停止

[docker-onlyビルド](#ビルド)の完了が前提です。基本経路は Dobot 仮想サービスです。同じContainer内に4つのshellを開きます。

`docker-hako`はFoundationの`python`、追加の`docker-ros-*` shellはROS 2専用環境を使います。Hostでattachを実行したらContainerのプロンプトを待ってから次のブロックを実行してください。

| 端末 | 実行するもの | 維持する状態 |
| --- | --- | --- |
| `docker-hako` | Nova5 Runtime、必要に応じてMuJoCo Viewer、Host TCP Bridge | `RUNNING` |
| `docker-ros-bridge` | Dobot service / topic launch。追加attach shell | 起動したまま |
| `docker-ros-monitor` | `/joint_states_robot` の monitor。追加attach shell | 受信したまま |
| `docker-ros-control` | Dobot 公式サービスによる dry-run / 小動作。追加attach shell | 実行後に終了 |

TCP設定は同じContainer内の`HAKONIWA_WORK_DIR`へ生成済みです。host+dockerで使用する`HAKONIWA_ROS2_TCP_CONFIG` mountは必要ありません。

### 1. Nova5 Runtimeを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-hako`の`(hako)` shell |
| 実行ディレクトリ | Container内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | Dobot に適用済み Launcher、専用 Asset、TCP Bridge 設定 |
| この作業のゴール | Nova5 RuntimeとHost TCP Bridgeが`RUNNING`になる。 |

実行するコマンド（`docker-hako`の`(hako)` shell）:
```bash
python tools/recipe/nova5.py doctor
python tools/recipe/nova5.py start
python tools/recipe/nova5.py status
```

doctorの全項目が`[OK]`で、statusが`RUNNING`ならOKです。X11 Viewerを有効にした構成では、Nova5と周辺環境がHost画面に表示されることも確認します。

### 2. Dobot サービスと状態 topic を起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。この操作後のattach shellが`docker-ros-bridge`になる。 |
| 実行ディレクトリ | Host上の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のContainer、Runtime、build済みROS 2 Bridge |
| この作業のゴール | ROS 2 Bridgeが起動し、同じContainer内のTCP Bridgeへの接続を維持する。 |

新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認します。次のブロックだけを実行します。

実行するコマンド（通常のHost terminal。Containerに入る）:
```bash
bash docker/attach.bash jazzy
```

Containerのプロンプトが出てから、次を実行します。

実行するコマンド（`docker-ros-bridge`）:
```bash
cd ../hakoniwa-robot-arm
export DOBOT_WORK="$HAKONIWA_WORK_DIR"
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

Service Bridge と topic Bridge が終了せず動作を継続すればOKです。この端末は開いたままにします。

### 3. JointStateを観察する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 新しい通常Host terminal。この操作後のattach shellが`docker-ros-monitor`になる。 |
| 実行ディレクトリ | Host上の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 起動中のRuntimeとROS 2 Bridge、build済みサンプル |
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
export DOBOT_WORK="$HAKONIWA_WORK_DIR"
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

新しい通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認します。次のブロックだけを実行します。

実行するコマンド（通常のHost terminal。Containerに入る）:
```bash
bash docker/attach.bash jazzy
```

Containerのプロンプトが出てから、次を実行します。`hakoniwa_arm_samples control` と公式 `dobot_demo demo` は同じ `/dobot_bringup_ros2/srv/*` を呼び、箱庭専用の宛先には固定されていません。dry-run の `GetAngle` も実機の同名サービスに届く可能性があり、`--execute` は実機を動かし得ます。**この箱庭手順では実機 driver を停止するか別の ROS domain に分離し、同名サービスの競合がないことを確認してから進んでください。** [安全上の警告](../reference/dobot-services.md)を参照してください。

実行するコマンド（`docker-ros-control`）:
```bash
cd ../hakoniwa-robot-arm
export DOBOT_WORK="$HAKONIWA_WORK_DIR"
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 service type /dobot_bringup_ros2/srv/GetAngle
ros2 service call /dobot_bringup_ros2/srv/GetAngle dobot_msgs_v4/srv/GetAngle '{}'
ros2 run hakoniwa_arm_samples control
```

dry-run で J1 +3° の目標を点検後、同じ `docker-ros-control` 端末で小動作を実行します。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 run hakoniwa_arm_samples control --execute --delta-deg 3
```

monitor と（有効な場合）Viewer で位置の変化を確認します。続いて箱庭だけで公式デモを実行します。50° の絶対移動を含むため、[安全上の警告](../reference/dobot-services.md)を先に読み、同じ ROS domain に同名サービスを出す実機 driver がいないことを再確認してください。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 run dobot_demo demo
```

monitor で連続する移動を確認します。

### 5. 終了する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `docker-ros-control`、`docker-ros-monitor`、`docker-ros-bridge`、最後に`docker-hako` |
| 実行ディレクトリ | `docker-hako`ではContainer内の`hakoniwa-robot-arm` repository root |
| この作業の入力成果物 | 動作確認済みで起動中の全process |
| この作業のゴール | ROS 2 process、Nova5 Runtime、Containerがすべて終了する。 |

先に `docker-ros-control` 端末で次のコマンドを実行します。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 service call /dobot_bringup_ros2/srv/DisableRobot dobot_msgs_v4/srv/DisableRobot '{}'
```

monitor と launch を Ctrl+C で停止します。`docker-hako`でRuntimeを停止します。

実行するコマンド（`docker-hako`の`(hako)` shell）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`TERMINATED`を確認した後、attach shellを`exit`し、最後に`docker-hako`のchild shellと親Container shellを順に`exit`します。Containerは削除されますが、Host mount上のbuild、設定、ログは残ります。

Linux HostでX11接続を許可した場合は、Host側で許可を戻します。

```bash
xhost -si:localuser:root
```
