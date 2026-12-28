# Ubuntu の ROS 2 Humble・Jazzy で仮想アームを使う

| Ubuntu | ROS 2 | ROS 側の `/usr/bin/python3` | 既定の作業先 |
| --- | --- | --- | --- |
| 22.04 | `humble` | 3.10 | `../work-ros2-humble/<robot>` |
| 24.04 | `jazzy` | 3.12 | `../work-ros2/<robot>` |

| `--robot` | 構築するもの | ROS 側で確認する関節状態 |
| --- | --- | --- |
| `nova5` | Dobot 仮想サービス、Native RPC、専用 Asset、状態配信用 Bridge | `/joint_states_robot` |
| `fr5` | FR5 用 TCP Bridge と軌道・状態の binding | `/joint_states` |
| `so101` | SO-101 用 TCP Bridge と軌道・状態の binding | `/joint_states` |

この手順は同一ホスト内のシミュレーション用です。TCP 接続先と待ち受けは `127.0.0.1` です。Nova5 は公式リポジトリの `dobot_msgs_v4` と `dobot_demo` だけを使い、実機ドライバはビルドも起動もしません。FR5 と SO-101 には Dobot パッケージや RPC を導入しません。

## ホストの準備と構築

1. [共通の clone 手順](standalone.md#共通の手順)で Robot Arm を準備します。
2. 利用する Ubuntu に合わせて、ROS 2 の apt リポジトリとホストの前提条件を用意します。インストーラは OS パッケージを変更しません。

### Ubuntu 22.04・Humble

[ROS 2 Humble の Ubuntu 向け手順](https://docs.ros.org/en/humble/Installation/Ubuntu-Install-Debs.html)で ROS 2 の apt リポジトリを設定します。Foundation にはシステム Python とは別に、開発ヘッダと venv を備えた CPython 3.12 以上を用意します。以下は [Humble の開発用 Dockerfile](../../docker/Dockerfile.humble)と同じ PPA で 3.12 を導入する例です。

```bash
sudo apt update
sudo apt install -y software-properties-common
sudo add-apt-repository ppa:deadsnakes/ppa
sudo apt install -y git ruby build-essential binutils libboost-dev libgl1-mesa-dev libglfw3-dev \
  python3.12 python3.12-venv python3.12-dev python3-venv python3-dev \
  ros-humble-ros-base python3-colcon-common-extensions bubblewrap
```

[CMake](https://cmake.org/download/) 3.26 以上を `PATH` に追加し、`cmake --version` で確認してください。Ubuntu 22.04 標準の CMake 3.22 では Foundation の Stable ABI ビルドに必要な機能が不足します。

### Ubuntu 24.04・Jazzy

[Ubuntu 24.04 の前提パッケージ](standalone.md#ubuntu-2404)と [ROS 2 Jazzy の Ubuntu 向け手順](https://docs.ros.org/en/jazzy/Installation/Ubuntu-Install-Debs.html)に従って準備し、次を導入します。

```bash
sudo apt update
sudo apt install -y ros-jazzy-ros-base python3-colcon-common-extensions bubblewrap
```

### 構築

ROS、Foundation、venv を有効にしていない Bash で、`hakoniwa-robot-arm` のルートから実行します。以下では Humble を使います。Ubuntu 24.04 では `distro=jazzy` に変更します。

```bash
robot=nova5  # fr5 または so101 も選択可能
distro=humble
./install.sh --robot "$robot" --ros2 "$distro" --check
```

**Viewer で操作する場合**は次のコマンドで構築し、[端末ごとの起動手順](../operation/ros2.md)へ進みます。

```bash
./install.sh --robot "$robot" --ros2 "$distro"
```

**画面なしで自動確認する場合**は次のコマンドで構築し、続けて動作試験を行います。

```bash
./install.sh --robot "$robot" --ros2 "$distro" --headless --non-interactive
```

`--check` は通信や生成を行わず、ホストのツール、指定された ROS 2 のパッケージ、システム Python、出力先を確認します。表示された不足パッケージを追加して再実行してください。構築には GitHub と Python パッケージへのアクセスが必要です。`--headless` を外すと Viewer 付きになります。

`[OK] Installed` が表示されたら構築完了です。Workspace、Runtime、TCP Bridge、ROS、機種別の各 doctor と依存バージョンの照合が済んでいます。

## ROS 2 経由で動きを自動確認する

構築した機種と作業先を使います。ROS の setup や端末 profile は読み込まず、シミュレータを起動していない通常の Bash で実行します。

```bash
./test.sh --robot "$robot" --ros2 "$distro" --smoke
```

テストは Bubblewrap でネットワーク、IPC、PID を分離し、DDS と箱庭の共有メモリ、Launcher セッション、ログも実行ごとに分けます。ネットワークにはループバックだけを用意します。ユーザー名前空間を利用できない環境や、外部に接続する設定、想定外の ROS ノードを検出した場合は指令を送りません。分離できない場合は、対応する Ubuntu ホストか下記の GitHub Actions を使ってください。

| 機種 | 確認内容 |
| --- | --- |
| Nova5 | 仮想サービスと `/joint_states_robot` を確認後、[既存のサービス試験](../../tools/dobot/virtual_ros_roundtrip.py)を実行。ServoJ の受理、GetAngle での移動途中の角度、Stop 後の保持と再開、MovJ の順次実行、MovL の応答、JointState の第1関節の変位を確認 |
| FR5、SO-101 | 機種別デモ軌道を `/joint_trajectory` に送信。`/joint_states` で6関節の名前と有限値を照合し、[standalone と同じ基準](standalone.md#3-シミュレータで動きを確認する)で動作途中の変位を確認 |

Nova5 は `--base-axis-only` で肩を 0° に保ち、第1軸で MovJ の順次実行と MovL の関節目標を確認します。重力補償のない `nova5.contact.xml` では、従来のデモの肩指令 −8° に対して実測値が約 −10.27° に落ち着き、1件目の到達判定を満たさないためです。従来の肩を動かすシナリオは `virtual_ros_roundtrip.py` の既定として残しています。

試験ではインストール済みの Bridge と仮想サービスのノードをテスト側で管理し、ノードを破棄してから ROS を終了します。Nova5 では続けて `ros2 launch` で仮想サービスと Bridge を2回起動し、毎回 JointState の受信、RobotMode の応答、SIGINT での正常終了とプロセスの残存がないことを確認します。`--ros2` を省略すると standalone 用の試験になります。

終了コードが 0 で、`ROS nodes stopped` と `Launcher TERMINATED` が表示されたら成功です。[試験のタイムアウト](../../tools/recipe/ros2_smoke.py)は次のとおりです。

| 機種 | ROS 操作プロセス | 分離環境の試験全体 |
| --- | ---: | ---: |
| Nova5 | 160秒 | 210秒 |
| FR5・SO-101 | 90秒 | 150秒 |

失敗時は表示された作業先の `ros2-test-*/test.log`、Plant と TCP Bridge の `.out` と `.err` を確認してください。同じコマンドで再試験できます。

[ROS 2 host arms](../../.github/workflows/ros2.yml) は [PR の変更範囲](../development/ci.md)に応じて実行します。main への push では Ubuntu 24.04／Jazzy の Nova5 を検証します。週1回の定期実行、手動実行では、Ubuntu 22.04／Humble と Ubuntu 24.04／Jazzy のホスト runner で上記の3機種を検証します。Humble では同じインストールを再実行し、依存の記録も照合します。Actions の `<distro>-<robot>-diagnostics` にはチェック結果、依存の記録と試験ログが、失敗時の `<distro>-<robot>-build` にはビルドログが7日間保存されます。

Ubuntu 24.04 で `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` と表示された場合は、[Ubuntu のユーザー名前空間に関する制限](https://documentation.ubuntu.com/release-notes/24.04/#unprivileged-user-namespace-restrictions)とホストの AppArmor 設定を確認してください。Actions はビルド前に分離を試し、必要な場合だけ一時 runner の `/usr/bin/bwrap` に `userns` を許可します。ローカルのスクリプトはホストの権限設定を変更しません。

## 生成先と再実行

- 既定の作業先はページ冒頭の表を参照してください。ROS workspace はその下の `ros2/` です。変更する場合は各コマンドに `--work-dir /absolute/path` を渡します。従来の環境変数を使う場合は各コマンドに `--inherit-env` を渡し、実行前に `HAKONIWA_WORK_DIR` と、必要に応じて `HAKONIWA_ROS2_WS` を指定します。機種と ROS ディストリビューションごとに作業先を分けます。
- 構築の開始時に作業先の `ros-install.json` に機種と ROS ディストリビューションを記録します。途中で失敗した場合は、同じ機種・構成で再実行できます。以前の構築で作られたファイルから構成を確認できない場合は、新しい作業先で構築してください。
- Foundation は利用できる CPython 3.12 以上から `foundation/install/python` を構築します。ROS 用 venv は別に、選んだ Ubuntu の `/usr/bin/python3` から作成します。各ビルドに必要な setup は子プロセス内で読み込みます。
- [共通依存の選択と再実行](standalone.md#生成先と再実行)に加え、[ROS 用の固定版](../../tools/dobot/versions.json)を作業先の `sources/<robot>/ros2/` に取得します。ROS 用 Endpoint は [Foundation と同じ SHA](../../versions/standalone.json) を使い、Core なしで別にビルドします。成功時の `standalone-versions.json` には `ros2` と `repositories` 内の `ros2/` 付きの依存が追加されます。
- 再構築前にシミュレータを停止してください。生成した Launcher と binding は毎回作り直します。手動設定は別の場所に保管してください。依存の SHA 不一致やローカル変更で停止した場合は、既存のソースを残して新しい作業先・ROS workspace を選べます。

構築後は [3つの端末で起動し、仮想アームに指令を送る手順](../operation/ros2.md)へ進みます。[エラーの調査](../operation/ros2.md#エラーの調査)には工程ごとのログをまとめています。

## ROS 2 の更新と復旧

シミュレータ、Bridge、操作ノードを停止し、新しい端末で初回と同じ機種、ROS ディストリビューション、作業先、表示設定を指定して再実行します。

```bash
./install.sh --robot nova5 --ros2 jazzy --headless --dry-run
./install.sh --robot nova5 --ros2 jazzy --headless --update
```

通常の install でも同じ更新判定を行います。従来の構築先はそのまま使用できます。固定依存やモデルの変更時は `generations/<id>/` に Foundation、Runtime、ROS ワークスペースをまとめて構築し、検証成功時だけ `active-profiles` リンクを切り替えます。起動、停止、テストもこのリンクを参照します。旧版から移行する際は一度 install を実行し、以後は新しい端末で [操作手順](../operation/ros2.md) の `active-profiles/activate-host-ros-bridge.bash` を読み直してください。既に設定したシェルの環境は自動では変わりません。

失敗時は同じコマンドで再試行できます。旧世代で起動する場合はリポジトリも対応する版に戻してください。旧世代は自動削除しません。`--inherit-env` で外部の `HAKONIWA_ROS2_WS` を指定している場合は世代更新を停止します。外部の作業先は保持し、変数を解除して世代専用のワークスペースに移行してください。
