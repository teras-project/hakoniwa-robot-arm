# インストーラの使い方

インストーラは指定した機種の依存リポジトリとモデルを取得し、Foundation、モデル変換、Launcher 生成、ビルド、診断まで実行します。画面表示や ROS 2 ノードの起動は、構築が終わってから行います。

## 環境と機種を選ぶ

[機種別の対応表](../reference/robots.md)で利用できる構成を確認し、各ガイドに従って OS 側のツールを準備します。OS のパッケージはインストーラで変更しません。ホスト上の各コマンドは `hakoniwa-robot-arm` のルートで実行します。

| 構成・前提条件 | 構築 | 操作または試験 | 既定の生成先 |
| --- | --- | --- | --- |
| [Ubuntu 24.04・macOS Apple Silicon](standalone.md) | `./install.sh` | `./run.sh`・`./test.sh` | `../work-standalone/<robot>` |
| [Windows native x64](windows.md) | `.\install.ps1` | `.\run.ps1`・`.\test.ps1` | `..\work-standalone\<robot>` |
| [Ubuntu 24.04・ROS 2 Jazzy](ros2.md) | `./install.sh` | `./run.sh`・`./test.sh`（3コマンドに `--ros2 jazzy` を指定） | `../work-ros2/<robot>` |
| [Ubuntu 22.04・ROS 2 Humble](ros2.md#ubuntu-2204humble) | `./install.sh` | `./run.sh`・`./test.sh`（3コマンドに `--ros2 humble` を指定） | `../work-ros2-humble/<robot>` |
| [Linux・ローカル Docker Engine](docker.md) | `./docker/arm.bash install` | `./docker/arm.bash test` | `../work-docker-arms/<robot>/work` |

Nova5（`nova5`）、FR5（`fr5`）、SO-101（`so101`）は上記の全構成で選べます。Ubuntu 24.04・macOS の箱庭単体では [iiwa 14](../advanced/iiwa14.md)（`--robot iiwa14`）に加え、[Excavator の移動モデル](standalone.md#mathscavator9000-の移動モデル)も `--robot excavator` で構築できます。iiwa 14 と Excavator では `--shared-root` を使えません。別の機種に切り替える前にシミュレータを停止してください。

## ホスト用コマンドの指定

| 指定 | 使い方 |
| --- | --- |
| `--robot <robot>` | 省略時は `nova5`。構築・起動・停止・試験に同じ値を使う |
| `--list`・`--all` | install 専用。`--robot` の代わりに指定。`--list` で[構成ごとの対象機種](standalone.md#複数機種をまとめて構築する)と作業先を確認し、`--all` で同じ順に構築する |
| `--shared-root <path>` | 箱庭単体の3機種で[互換性のあるビルドを共有](standalone.md#単体構成の共通基盤を試すlinux--macos--windows)する。Excavator と iiwa 14 は対象外 |
| `--rpc-service-config` | [SO-101 の非同期 RPC](../development/rpc-services.md)。install では `--rpc-manifest` と組にして指定。必要なら `--rpc-client` を追加。run の start にも同じサービス定義を指定 |
| `--gamepad` | [DualSense 用の構成](standalone.md#dualsense-で手動操作する)。install・run・test に指定し、既定では `../work-gamepad/<robot>` を使う |
| `--sensors` | 箱庭単体で [SO-101 の力覚と LiDAR](../development/sensors.md)または [iiwa 14 の力覚](../advanced/iiwa14.md)を有効化。install・run・test に指定 |
| `--ros2 humble`・`--ros2 jazzy` | Ubuntu の ROS 2 連携用。省略時は箱庭単体を選択 |
| `--check` | install 専用。前提ツールなどをオフラインで調べて終了。構築は行わない |
| `--environment yes`・`--environment no` | install 専用。既定は `yes`。機種ごとの床や障害物とその衝突判定を有効にする。Excavator は指定にかかわらず `no` |
| `--headless` | install 専用。Viewer を無効にする。画面表示へ戻すには停止後にこの指定を外して再構築 |
| `--non-interactive` | install 専用。Git と pip の対話入力を無効にする。依存のダウンロードには通信が必要 |
| `start`・`status`・`stop` | run 専用。インストール済みのシミュレータを操作する |
| `--smoke` | test 専用。画面なしの構成で起動・動作確認・終了をまとめて実行する |

Docker-only は専用のイメージを作成してから `check` → `install` → `test` の順に実行します。`--robot` は必須です。上記のホスト用オプションは渡しません。

## FR5 でデモと自動試験を選ぶ

以下は Ubuntu の箱庭単体で FR5 を使う例です。各コマンドが成功してから次へ進みます。

### 自分で起動して見る

```bash
./install.sh --robot fr5 --check
./install.sh --robot fr5
./run.sh --robot fr5 start
./run.sh --robot fr5 status
```

`RUNNING` と Viewer 上のデモを確認したら、`./run.sh --robot fr5 stop` で終了します。次回は [run コマンド](../operation/standalone.md)だけで起動できます。

### 画面なしで自動試験する

```bash
./install.sh --robot fr5 --headless --non-interactive
./test.sh --robot fr5 --smoke
```

`observed motion` に6関節が並び、`Launcher TERMINATED` と表示されて終了コードが 0 なら成功です。実機や Viewer の確認は含みません。

## 作業先を変更する場合

SO-101 では `--environment yes` で把持用のキューブと爪パッドも追加されます。標準デモの軌道は変わりません。[把持デモ](../examples/so101-grasp.md)は別手順です。

同じ作業先で周辺環境や Viewer の有無を切り替えると、最後に構築した設定が使われます。両方を保持する場合も作業先を分けてください。

ホストでは install / run / test に同じ `--work-dir /absolute/path` を渡すと、機種・構成ごとに作業先を指定できます。既定では親シェルの `HAKONIWA_*` と `HAKO_*` を子プロセスに引き継ぎません。従来の環境変数を使う場合は各コマンドに `--inherit-env` を付けます。両方を指定すると `--work-dir` が優先されます。ROS 2 の構築には引き続き未設定の新しいシェルを使います。ROS workspace は既定でその下の `ros2/` です。Docker-only では別に `HAKONIWA_DOCKER_ROOT` を使います。

インストールの記録は作業先の `standalone-versions.json` にあります。[依存の照合と再実行](standalone.md#生成先と再実行)と[起動できない場合の確認点](../operation/troubleshooting.md#動かないとき)を参照してください。手動構築の `work-host` はインストーラの既定の生成先とは異なります。

## ROS 2 から箱庭を操作する

[ROS 2 の操作例](../operation/ros2.md#手動で起動と受信を確認する)でシミュレータと Bridge を起動し、Nova5 は仮想サービス、FR5 と SO-101 は topic で動かします。[独自のノード](../examples/custom-ros2-nodes.md)や[実機接続、Host + Docker](../advanced/README.md)は専用の手順で準備します。
