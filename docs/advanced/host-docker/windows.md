# Windows の仮想アームと Docker Desktop の ROS 2 を接続する

- Nova5・FR5・SO-101 は [`desktop.ps1` で自動構築・動作試験](#powershell-での自動構築実験版)ができます。
- Nova5 を手動構築する場合は [準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止) の順に進みます。

## PowerShell での自動構築（実験版）

[Windows 単体構成](../../installation/windows.md) と同じ x64 Developer PowerShell、Python 3.12、vcpkg を用意し、Docker Desktop の Linux コンテナを有効にします。短いローカルパスに配置し、リポジトリと隣接する `work-desktop` ディレクトリへのファイル共有を許可してください。リポジトリ直下で実行すると、`install` は Jazzy のイメージも作成します。

```powershell
$robot = 'nova5'  # fr5 または so101 も指定可能
.\desktop.ps1 install --robot $robot --headless
.\desktop.ps1 test --robot $robot
```

再構築は停止後に同じ install を実行します。test はホスト上で起動し、Linux コンテナ内で操作と JointState の確認を行い、コンテナとシミュレータを終了します。Viewer を使う場合は次の順で実行します。

```powershell
# 端末 A
.\desktop.ps1 install --robot nova5
.\desktop.ps1 start --robot nova5
# 端末 B
.\desktop.ps1 control --robot nova5
# 操作が終わったら端末 A
.\desktop.ps1 status --robot nova5
.\desktop.ps1 stop --robot nova5
```

コンテナ内の Bash は自動実行されます。ホストの `..\work-desktop\<robot>\recipes\<robot>-joint-trajectory-control\config\ros2-tcp` は `/work/recipes/<robot>-joint-trajectory-control/config/ros2-tcp` に読み取り専用でマウントされます。コンテナ内では次の順で環境を読み込みます（Nova5 の例。単独実行には専用の loopback 中継と環境設定が必要です）。

```bash
source /work/ros2/activate.bash
source /work/dobot-ros/install/setup.bash
source /work/dobot-types/activate.bash
source /work/dobot-apps/install/setup.bash
python /arm/tools/control/ros2_motion.py nova5
```

Nova5 では `/work/dobot-types` と `/work/dobot-services` をホストの同名ディレクトリにコピーします。Windows の Foundation に対して PDU-RPC と専用 Asset を Release でビルドし、仮想サービスを使います。FR5 と SO-101 は topic 経由です。操作コンテナは外部ネットワークを使わず、実機ドライバには接続しません。

CI は Linux で生成した型・設定を Windows に転送し、Native RPC と専用 Asset のビルド、起動、Windows 内の仮想 RPC クライアントからの ServoJ による JointState の変化と終了を試験します。Windows 実機と Docker Desktop 間の通信、Viewer 表示は未検証です。以下の手動手順と自動構成の作業先を混在させないでください。

## 準備

以下は Nova5 の手動手順です。自動構築の作業先や接続設定と混在させないでください。

Nova5 RuntimeとMuJoCo ViewerをWindows 11 Host上でnative実行し、Dobot 公式 ROS 2サービスとJointState BridgeをDocker Desktop上で実行する準備手順です。Host側はPowerShell、Container内はBashで操作します。実機を使わず、箱庭で公式デモを確認します。**以下の手動手順での Windows と Docker Desktop の結合は未検証**です。失敗した段階で止め、成功済みとして扱わないでください。

端末: 手順1はWindows nativeセットアップに従い、手順2～3はWindows HostのPowerShell（`hakoniwa-business-pack`のrepository root）を使用します。ContainerのBashは[ビルド](#ビルド)から使用します。`powershell`ブロックは実行コマンド、表示結果は手順の成功条件を確認するためのものです。

### 1. Windows native環境を準備する

[Windows native箱庭単体セットアップ](../../development/windows.md#準備)の手順1から5までを完了してください。同じ手順で、次が準備されます。

- CPython 3.12、Ruby 3.3、CMake、Visual Studio 2022
- 書き込み可能な場所へcloneしたvcpkgと必要なpackage
- 同じ親ディレクトリにある`hakoniwa-business-pack`と`hakoniwa-robot-arm`
- Foundation toolchainとNova5のMJCF

Native PDU-RPCのビルドにはWindows Foundation prefixにインストールされたEndpoint CMake package、MSVC x64のCMakeツールチェーン、Gitが必要です。Docker内で生成するDobot型・service設定はWindows Hostから読める共有`work`へ置きます。公式Dobot checkoutとパッケージ、PDU-RPC/registry checkoutは[ビルド](#ビルド)で準備します。`dobot_demo/demo.py`は変更しません。

以降の例では、両repositoryの親を`C:\work\hakoniwa-robot-arm-workspace`、Business Packのworkを`hakoniwa-business-pack\work`とします。

### 2. Docker Desktopを準備する

Docker DesktopをLinux container modeで起動し、PowerShellで確認します。

```powershell
docker version
docker info --format '{{.OSType}}/{{.Architecture}}'
```

ClientとServerのversion、および`linux/amd64`が表示されればOKです。Serverへ接続できない場合は、Docker Desktopの起動完了を待って再実行します。

Docker Desktopでcheckoutの親ディレクトリのfile sharingを許可してください。ContainerからHostへの接続名は`host.docker.internal`です。TCP 54001（状態Bridge）と54020（Dobot PDU-RPC）を使用するため、Windows Defender Firewallは組織のポリシーに従い必要なPrivate networkだけを許可し、Public network全体を安易に許可しないでください。

### 3. FoundationとRecipeを検査する

`hakoniwa-business-pack`のrepository rootで実行します。

```powershell
Get-Location
```

`hakoniwa-business-pack`のrepository rootであることを確認してから実行します。

```powershell
python tools\workspace.py doctor

python tools\workspace.py run -- python tools\recipe.py doctor `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-joint-trajectory-control.yaml

python tools\workspace.py run -- python tools\foundation.py doctor `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-joint-trajectory-control.yaml
```

Workspace doctorに`[NG]`がなく、RecipeとFoundationが`SATISFIED`ならOKです。Nova5 RecipeはWindowsのcallback-backed Endpoint向けに、共有callback assets runtimeと、Core本体を1つの`hako.dll`にする構成を明示要求します。Core本体をstaticのまま共有callback assetsだけを使うと、Core本体の写しがDLLごとにでき、buildが重複定義で失敗します。この構成はこのRecipeにだけ適用され、Linux/macOSでは無視されます。

生成済みreceiptでも選択結果を確認できます。

```powershell
Select-String `
  -Path .\work\foundation\install\share\hakoniwa\receipts\hakoniwa-core-pro.yaml `
  -Pattern 'callback_assets_shared: true', 'core_shared: true'
```

2行とも表示されればHost TCP Bridgeに必要なCore構成です。表示されない場合は、最新のBusiness Pack、Robot Arm、Coreを取得してRecipeを再configureしてください。

次は[Windows host+Dockerビルド](#ビルド)へ進んでください。Windows native Dobotビルド・結合はまだ検証していません。

## ビルド

[セットアップ](#準備)でWindows native Foundation／Nova5 MJCFとDocker Desktopを準備してから実行します。**ROS launch の既定は箱庭**です。Windows HostはPowerShell、ROS 2 Jazzy ContainerはBashです。この手動手順での Windows と Docker Desktop の結合は**未検証**です。各段階の確認に失敗したら先へ進まず、旧topic経路を代わりに起動しないでください。

| 端末 | 作業ディレクトリ | 役割 |
| --- | --- | --- |
| Host PowerShell | `hakoniwa-business-pack`ルート | Host Launcher／Runtimeの構築 |
| 新しいHost PowerShell | `hakoniwa-robot-arm`ルート | Docker起動。開いたまま維持 |
| `docker-ros-bridge` | Containerの`/workspace/hakoniwa-robot-arm` | 公式Dobot ROS／PDU型／bindingの構築 |
| 別のHost PowerShell | `hakoniwa-robot-arm`ルート | Windows native RPC／専用Assetの構築 |

### 1. Windows HostでLauncherと基礎Runtimeを構築

`hakoniwa-business-pack`ルートのPowerShellで実行します。`host.docker.internal`はContainerからWindows HostのTCP Bridgeに到達するための名前です。

```powershell
Get-Location
$env:HAKONIWA_ROS2_TCP_HOST = 'host.docker.internal'
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py configure `
  --ros2-tcp --environment --realtime-sync-cycle-msec 50
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py build
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\ros2_tcp.py doctor --robot nova5
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py doctor
```

`Get-Location`がBusiness Packルート、`ROS 2 TCP`が`enabled`、doctorがすべて`[OK]`であることを確認します。現段階の基礎AssetはまだDobotサービスを処理しません。

### 2. Docker imageと共有mountを用意

別のPowerShellで`hakoniwa-robot-arm`ルートを開きます。checkout親（例`C:\work\hakoniwa-robot-arm-workspace`）を`/workspace`に、HostのROS TCP設定を`/ros2-tcp:ro`にmountします。Containerの`/workspace/hakoniwa-business-pack/work`はHostの`hakoniwa-business-pack\work`と**同じ共有ディレクトリ**です。Windows HostへLinuxの実行ファイルを移すことはしません。

```powershell
Get-Location
docker build --file .\docker\Dockerfile.jazzy `
  --tag hakoniwa-arm-dev:jazzy .\docker
docker image inspect hakoniwa-arm-dev:jazzy `
  --format '{{.RepoTags}} {{.Os}}/{{.Architecture}}'

$workspaceRoot = (Resolve-Path ..).Path
$ros2TcpConfig = (Resolve-Path `
  ..\hakoniwa-business-pack\work\recipes\nova5-joint-trajectory-control\config\ros2-tcp).Path
docker run --rm -it `
  --name hakoniwa-arm-dev-jazzy `
  --network bridge `
  --volume "${workspaceRoot}:/workspace" `
  --volume "${ros2TcpConfig}:/ros2-tcp:ro" `
  --workdir /workspace/hakoniwa-business-pack `
  --env HAKONIWA_COMPOSER=/workspace/hakoniwa-business-pack `
  --env HAKONIWA_BUSINESS_PACK_ROOT=/workspace/hakoniwa-business-pack `
  --env ARM_PACK=/workspace/hakoniwa-robot-arm `
  --env HAKONIWA_WORK_DIR=/workspace/work-docker-jazzy `
  --env HAKONIWA_ROS2_WS=/workspace/hakoniwa-business-pack/work/ros2 `
  --env HAKONIWA_ROS2_TCP_CONFIG=/ros2-tcp `
  --env HAKONIWA_ROS_BINDING=/ros2-tcp/ros/binding.json `
  hakoniwa-arm-dev:jazzy bash
```

imageが`linux/amd64`で、ContainerのBash promptが表示されることを確認します。このPowerShellとContainerを最後まで開いたままにします。mountに失敗した場合はDocker Desktopのfile sharingを確認します。

### 3. Containerで公式メッセージ、PDU-RPC／型、bindingを生成

まず `docker-ros-bridge`（Container Bash）で次の設定を行います。

```bash
cd /workspace/hakoniwa-robot-arm
source /opt/ros/jazzy/setup.bash
export DOBOT_WORK=/workspace/hakoniwa-business-pack/work
export ROS_DISTRO=jazzy
export DOBOT_RPC_ADDRESS=host.docker.internal
```

次に、**同じ `docker-ros-bridge` 端末で**[Dobot共通ビルド手順の**1 → 2 のみ**](../../development/dobot-build.md)を順に実行します。共通手順3はWindows Nativeには適用せず、以下の手順4・5でWindows HostのRPCとAssetをビルドします。実機 driver はビルドしません。

共通手順の最後に`ros2 pkg executables dobot_demo`で`dobot_demo demo`、`ros2 pkg executables hakoniwa_dobot`で`hakoniwa_dobot configure`が見え、`$DOBOT_WORK/dobot-types/pdu/offset`と`$DOBOT_WORK/dobot-services/rpc/endpoints/dobot_virtual.json`が生成されたことを確認します。公式checkoutとregistryを変更しません。生成されたRPC endpoint JSONの参照は相対パスなので、Hostでは同じ共有`work`をWindowsパスで指定します。

### 4. Windows HostでNative PDU-RPCをインストール

新しいHost PowerShellを`hakoniwa-robot-arm`ルートで開きます。手順3が取得した`hakoniwa-pdu-rpc`と`hakoniwa-pdu-registry`はRobot Armの兄弟checkoutです。Windows Foundation Endpoint **CMake package** が存在しなければここで停止します（そのFoundationではNative RPCをビルドできません）。Visual Studio 2022 x64でRPCをビルド・インストールします。Containerの`/workspace/...`パスをHostのCMakeへ渡してはいけません。

```powershell
$dobotWork = (Resolve-Path ..\hakoniwa-business-pack\work).Path
$foundation = Join-Path $dobotWork 'foundation\install'
$registry = (Resolve-Path ..\hakoniwa-pdu-registry).Path
if (-not (Test-Path (Join-Path $foundation 'lib\cmake\hakoniwa_pdu_endpoint'))) {
  throw 'Windows Foundation Endpoint CMake package not found; stop here'
}
if (-not (Test-Path (Join-Path $dobotWork 'dobot-types\pdu\offset'))) {
  throw 'Dobot PDU types missing; finish Container build first'
}
cmake -S ..\hakoniwa-pdu-rpc -B "$dobotWork\dobot-rpc-build" `
  -G "Visual Studio 17 2022" -A x64 `
  "-DHAKO_PDU_ENDPOINT_PREFIX=$foundation" `
  "-DHAKONIWA_PDU_REGISTRY_DIR=$registry" `
  "-DCMAKE_INSTALL_PREFIX=$dobotWork\dobot-rpc-native" `
  -DCMAKE_INSTALL_LIBDIR=lib `
  -DHAKO_PDU_RPC_BUILD_TESTS=OFF -DHAKO_PDU_RPC_BUILD_EXAMPLES=OFF
cmake --build "$dobotWork\dobot-rpc-build" --config Release --parallel 2
cmake --install "$dobotWork\dobot-rpc-build" --config Release
Test-Path "$dobotWork\dobot-rpc-native\lib\cmake\hakoniwa_pdu_rpc\hakoniwa_pdu_rpcConfig.cmake"
```

最後が`True`でなければ停止します。GeneratorやFoundation Endpointが非互換なら先へ進まないでください。

### 5. Windows Dobot AssetをビルドしLauncherを適用

同じHost PowerShell（Robot Armルート）です。基礎RuntimeのCMake cacheにあるFoundation／Runtime／MuJoCoの設定を引き継いで専用Assetをビルドします。Windowsでは依存DLLが必要です。`robot-arm-dobot-asset`のWindows post-build DLL copyが有効な版を使い、生成されたexeの隣に必要なDLLが存在することを確認します。

```powershell
$buildDir = Join-Path $dobotWork 'recipes\nova5-joint-trajectory-control\build'
cmake -S . -B "$buildDir" `
  -DHAKO_ARM_ENABLE_DOBOT=ON `
  "-DHAKO_DOBOT_PDU_DIR=$dobotWork\dobot-types" `
  "-Dhakoniwa_pdu_rpc_DIR=$dobotWork\dobot-rpc-native\lib\cmake\hakoniwa_pdu_rpc"
cmake --build "$buildDir" --target robot-arm-dobot-asset --config Release --parallel 2
```

ビルドが失敗したらここで停止し、Launcher は変更しません。実行ファイルとDLLを確認します。

```powershell
$binary = @("$buildDir\bin\robot-arm-dobot-asset.exe",
            "$buildDir\bin\Release\robot-arm-dobot-asset.exe") |
  Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $binary) { throw 'robot-arm-dobot-asset.exe not found; stop here' }
$binary = (Resolve-Path $binary).Path
Get-ChildItem (Split-Path $binary) -Filter '*.dll'
```

確認できた場合のみ、同じPowerShellでLauncherを切り替えます。

```powershell
python tools\dobot\adapt_launcher.py `
  --launcher "$dobotWork\recipes\nova5-joint-trajectory-control\config\launcher.json" `
  --binary "$binary" `
  --services "$dobotWork\dobot-services\rpc\rpc-server-services.json" `
  --endpoint "$dobotWork\dobot-services\rpc\endpoints\dobot_virtual.json"
Test-Path "$dobotWork\recipes\nova5-joint-trajectory-control\config\launcher.pre-dobot.json"
```

最後が`True`で、exeの隣に必要なEndpoint等のDLLが揃っていることを確認します。`adapt_launcher.py`はWindowsパスをLauncherへ書き込みます。`nova5.py configure`を再実行した場合は**停止してから**再度Launcherを適用します。成功した場合のみ[起動・動作確認](#起動と停止)へ進んでください。

## 起動と停止

[Dobot の操作上の注意](../../reference/dobot-services.md)を確認してください。

[ビルド](#ビルド)のWindows Native PDU-RPC／専用Asset、Container内の公式ROSメッセージ・PDU型・service/topic binding、Launcherの切り替えが**すべて成功した場合のみ**実行します。**Windows Host + DockerのDobot結合は未検証です。** ROS launch は既定で箱庭だけに接続します。この手順では実機に接続しません。

| 端末 | 環境・実行するもの |
| --- | --- |
| `host-hako` | Windows PowerShell、`hakoniwa-business-pack`ルート：Windows Native AssetとHost TCP Bridge |
| `docker-ros-bridge` | [ビルド](#ビルド)から開いたContainer Bash：Dobot service/topic launch |
| `docker-ros-monitor` | 別のHost PowerShellから`docker exec`したContainer Bash：JointState |
| `docker-ros-control` | 別のHost PowerShellから`docker exec`したContainer Bash：安全なdry-run／小動作 |

### 1. Windows HostでDobot Assetを起動

`hakoniwa-business-pack`ルートのHost PowerShellで、Windows用に適用済みの`launcher.json`と`robot-arm-dobot-asset.exe`を確認してから起動します。

```powershell
Get-Location
Test-Path .\work\recipes\nova5-joint-trajectory-control\config\launcher.pre-dobot.json
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py doctor
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py start
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py status
Test-NetConnection 127.0.0.1 -Port 54020
```

`launcher.pre-dobot.json`が存在し、doctorが`[OK]`、statusが`RUNNING`、`TcpTestSucceeded: True`となることを確認します。Viewerを使う場合はNova5も確認します。TCP 54020に接続できなければ、Native Assetの起動ログ、DLLの配置、Windows Defender Firewall、Host TCP Bridgeのログを調べて停止します。`Test-NetConnection`の接続成功だけではサービス機能の成功を意味しません。

### 2. DockerでDobot service/topic launchを起動

開いたままの`docker-ros-bridge`（Container Bash、`/workspace/hakoniwa-robot-arm`）で実行します。`/ros2-tcp/ros/binding.json`はWindows Hostが生成しread-only mountしたtopic binding、`/workspace/hakoniwa-business-pack/work/dobot-services`はContainerで生成したservice bindingです。両方を**同じlaunch**へ渡します。

```bash
cd /workspace/hakoniwa-robot-arm
export DOBOT_WORK=/workspace/hakoniwa-business-pack/work
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
test -f "$HAKONIWA_ROS_BINDING"
ros2 launch hakoniwa_dobot dobot.launch.py \
  service_binding:="$DOBOT_WORK/dobot-services/dobot-services.json" \
  offset_dir:="$DOBOT_WORK/dobot-types/pdu/offset" \
  rpc_output:="$DOBOT_WORK/dobot-services/rpc" \
  topic_binding:="$HAKONIWA_ROS_BINDING"
```

Service Bridgeとtopic Bridgeが終了せず起動し、RPCサーバーへ接続できることを次の端末から確認します。ContainerとHostでROSの`ROS_DOMAIN_ID`を混在させず、Containerの各ROS端末で同じ`activate.bash`をsourceしてください（既定73）。

### 3. JointStateを監視

新しいHost PowerShellから追加Container shellを開きます。**PowerShellのブロックとContainer Bashのブロックは別々に実行**してください。

```powershell
docker exec -it `
  --workdir /workspace/hakoniwa-robot-arm `
  hakoniwa-arm-dev-jazzy `
  /ros_entrypoint.sh bash
```

Container Bash（`docker-ros-monitor`）:

```bash
export DOBOT_WORK=/workspace/hakoniwa-business-pack/work
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 topic info /joint_states_robot
ros2 run hakoniwa_arm_samples monitor
```

`/joint_states_robot`の6軸が約1 Hzで表示されることを確認します。JointStateの角度はrad、Dobot `GetAngle`はdegです。topicがない場合はHost TCP Bridgeのstatus、read-only mountの`HAKONIWA_ROS_BINDING`、Docker launchを調べます。

### 4. サービスでdry-run後に小動作を確認

別のHost PowerShellから手順3と同じ`docker exec -it ... /ros_entrypoint.sh bash`で`docker-ros-control`を開きます。`hakoniwa_arm_samples control` と公式 `dobot_demo demo` は同じ `/dobot_bringup_ros2/srv/*` を呼び、箱庭専用の宛先には固定されていません。dry-run の `GetAngle` も実機の同名サービスに届く可能性があり、`--execute` は実機を動かし得ます。**この箱庭手順では実機 driver を停止するか別の ROS domain に分離し、同名サービスの競合がないことを確認してから** Container Bash で実行します。[安全上の警告](../../reference/dobot-services.md)も参照してください。

```bash
export DOBOT_WORK=/workspace/hakoniwa-business-pack/work
source "$DOBOT_WORK/ros2/activate.bash"
source "$DOBOT_WORK/dobot-ros/install/setup.bash"
source "$DOBOT_WORK/dobot-types/activate.bash"
source "$DOBOT_WORK/dobot-apps/install/setup.bash"
ros2 service type /dobot_bringup_ros2/srv/GetAngle
ros2 service call /dobot_bringup_ros2/srv/GetAngle dobot_msgs_v4/srv/GetAngle '{}'
ros2 run hakoniwa_arm_samples control
```

`GetAngle`の応答とdry-runの現在角・J1 +3°目標を点検します。**同じ ROS domain に同名サービスを出す実機 driver がいないことを再確認**してから、小動作を明示的に実行します。

```bash
ros2 run hakoniwa_arm_samples control --execute --delta-deg 3
ros2 service call /dobot_bringup_ros2/srv/GetAngle dobot_msgs_v4/srv/GetAngle '{}'
```

`control`は`EnableRobot`、`SpeedFactor=10%`、`MovJ`を使用します。応答`res=0`は受理であって到達ではありません。monitorの値とViewerの動きを確認してください。次に箱庭だけで公式デモを実行します。J1 50°／J2 -8°への絶対角移動を含むため、[安全上の警告と仮想MovL／DOの制限](../../reference/dobot-services.md)を読んでから実行してください。**実機に公式デモを送らないでください。**

実行するコマンド（`docker-ros-control`）:
```bash
ros2 run dobot_demo demo
```

monitor で連続する移動を確認します。

### 5. 停止

`docker-ros-control` 端末で次のコマンドを実行します。

実行するコマンド（`docker-ros-control`）:
```bash
ros2 service call /dobot_bringup_ros2/srv/DisableRobot dobot_msgs_v4/srv/DisableRobot '{}'
```

monitorとlaunchをCtrl+Cで止めてからHost PowerShell（Business Packルート）で実行します。

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py stop
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py status
```

`TERMINATED`を確認後、追加Container shellを`exit`し、最後に`docker-ros-bridge`を`exit`します。`--rm`で起動しているためContainerは削除されますが、`ros2-work-jazzy`の成果物はWindows Host側に残ります。

### 6. トラブルシューティング

| 症状 | 確認と対処 |
| --- | --- |
| `docker run`がHost pathをmountできない | Docker Desktopが起動済みか、checkoutを置いたdrive／directoryへのfile sharingが許可されているか確認する。 |
| ROS 2 BridgeがHostへ接続できない | Hostの`status`が`RUNNING`か、設定が`host.docker.internal`か、Windows Defender Firewallで必要な通信を拒否していないか確認する。 |
| Host TCP Bridgeが`0xc0000005`で終了する | 古いFoundation成果物が残っている可能性がある。最新revisionを取得してRecipeを再configureし、Core receiptの`callback_assets_shared: true`と`core_shared: true`を確認してから再buildする。 |
| `ros2 topic info`にtopicがない | Host TCP Bridge、Container側ROS 2 Bridgeの順で起動しているか、`HAKONIWA_ROS_BINDING`が`/ros2-tcp/ros/binding.json`を指しているか確認する。 |

調査時は、Hostの`work\recipes\nova5-joint-trajectory-control\logs\`と、各ROS 2端末の標準出力をセットで確認してください。
