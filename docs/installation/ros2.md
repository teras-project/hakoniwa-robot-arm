# Ubuntu 24.04 で ROS 2 Jazzy と仮想アームを使う

| `--robot` | 構築するもの | ROS 側で確認する関節状態 |
| --- | --- | --- |
| `nova5` | Dobot 仮想サービス、Native RPC、専用 Asset、状態配信用 Bridge | `/joint_states_robot` |
| `fr5` | FR5 用 TCP Bridge と軌道・状態の binding | `/joint_states` |
| `so101` | SO-101 用 TCP Bridge と軌道・状態の binding | `/joint_states` |

この手順は同一ホスト内のシミュレーション用です。TCP 接続先と待ち受けは `127.0.0.1` です。Nova5 は公式リポジトリの `dobot_msgs_v4` と `dobot_demo` だけを使い、実機ドライバはビルドも起動もしません。FR5 と SO-101 には Dobot パッケージや RPC を導入しません。

## ホストの準備と構築

1. [Ubuntu の前提パッケージと clone 手順](standalone.md#1-ホストを準備する)に従って Robot Arm を準備します。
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

**Viewer で操作する場合**は次のコマンドで構築し、[端末ごとの起動手順](../operation/ros2.md#手動で起動と受信を確認する)へ進みます。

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
| Nova5 | 仮想サービスと `/joint_states_robot` を確認後、[既存のサービス試験](../../tools/dobot/virtual_ros_roundtrip.py)を実行。ServoJ の受理、GetAngle での移動途中の角度、Stop 後の保持と再開、MovJ の順次実行、MovL の応答、JointState の第1関節の変位を確認 |
| FR5、SO-101 | 機種別デモ軌道を `/joint_trajectory` に送信。`/joint_states` で6関節の名前と有限値を照合し、[standalone と同じ基準](standalone.md#3-シミュレータで動きを確認する)で動作途中の変位を確認 |

Nova5 は `--base-axis-only` で肩を 0° に保ち、第1軸で MovJ の順次実行と MovL の関節目標を確認します。重力補償のない `nova5.contact.xml` では、従来のデモの肩指令 −8° に対して実測値が約 −10.27° に落ち着き、1件目の到達判定を満たさないためです。従来の肩を動かすシナリオは `virtual_ros_roundtrip.py` の既定として残しています。

Jazzy の試験ではインストール済みの Bridge と仮想サービスのノードをテスト側で管理し、ノードを破棄してから ROS を終了します。手動起動用の `ros2 launch` のシグナル処理は試験の対象外です。`--ros2 jazzy` を省略すると standalone 用の試験になります。

終了コードが 0 で、`ROS nodes stopped` と `Launcher TERMINATED` が表示されたら成功です。タイムアウトは ROS 側が90秒、分離環境全体が150秒です。失敗時は表示された作業先の `ros2-test-*/test.log`、Plant と TCP Bridge の `.out` と `.err` を確認してください。同じコマンドで再試験できます。

[ROS 2 Jazzy arms](../../.github/workflows/ros2.yml) は [PR の変更範囲](../development/ci.md)に応じて実行します。main への push、週1回の定期実行、手動実行では全機種を検証します。各機種を別々の Ubuntu 24.04 runner で構築し、同じコマンドで試験します。Actions の `jazzy-<robot>-diagnostics` にはチェック結果、依存の記録と試験ログが、失敗時の `jazzy-<robot>-build` にはビルドログが7日間保存されます。

Ubuntu 24.04 で `bwrap: loopback: Failed RTM_NEWADDR: Operation not permitted` と表示された場合は、[Ubuntu のユーザー名前空間に関する制限](https://documentation.ubuntu.com/release-notes/24.04/#unprivileged-user-namespace-restrictions)とホストの AppArmor 設定を確認してください。Actions はビルド前に分離を試し、必要な場合だけ一時 runner の `/usr/bin/bwrap` に `userns` を許可します。ローカルのスクリプトはホストの権限設定を変更しません。

## 生成先と再実行

- 既定の作業先は `../work-ros2/<robot>`、ROS workspace はその下の `ros2/` です。変更する場合は実行前に `HAKONIWA_WORK_DIR` と、必要に応じて `HAKONIWA_ROS2_WS` を指定します。専用の空ディレクトリか同じ機種・作業先で作成したものを使ってください。
- Foundation の Python は `foundation/install/python`、ROS 用 venv は ROS workspace の `venv` にあります。後者は `/usr/bin/python3` から作成します。各ビルドに必要な setup は子プロセス内で読み込みます。
- [共通依存の選択と再実行](standalone.md#生成先と再実行)に加え、[ROS 用の固定版](../../tools/dobot/versions.json)を作業先の `sources/<robot>/ros2/` に取得します。ROS 用 Endpoint は Foundation と別にビルドします。成功時の `standalone-versions.json` には `ros2` と `repositories` 内の `ros2/` 付きの依存が追加されます。
- 再構築前にシミュレータを停止してください。生成した Launcher と binding は毎回作り直します。手動設定は別の場所に保管してください。依存の SHA 不一致やローカル変更で停止した場合は、既存のソースを残して新しい作業先・ROS workspace を選べます。

構築後は [3つの端末で起動し、仮想アームに指令を送る手順](../operation/ros2.md)へ進みます。[エラーの調査](../operation/ros2.md#エラーの調査)には工程ごとのログをまとめています。
