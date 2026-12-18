# インストーラの使い方

インストーラは指定した1機種の依存リポジトリとモデルを取得し、Foundation、モデル変換、Launcher 生成、ビルド、診断まで実行します。画面表示や ROS 2 ノードの起動は、構築が終わってから行います。

## 環境と機種を選ぶ

各ガイドの最初に OS 側で準備するパッケージと clone 手順があります。OS のパッケージはインストーラで変更しません。ホスト上の各コマンドは `hakoniwa-robot-arm` のルートで実行します。

| 構成・前提条件 | 構築 | 操作または試験 | 既定の生成先 |
| --- | --- | --- | --- |
| [Ubuntu 24.04・macOS Apple Silicon](host-standalone/installer.md) | `./install.sh` | `./run.sh`・`./test.sh` | `../work-standalone/<robot>` |
| [Windows native x64](windows-host-standalone/installer.md) | `.\install.ps1` | `.\run.ps1`・`.\test.ps1` | `..\work-standalone\<robot>` |
| [Ubuntu 24.04・ROS 2 Jazzy](host-ros2/installer.md) | `./install.sh` | `./run.sh`・`./test.sh`（3コマンドに `--ros2 jazzy` を指定） | `../work-ros2/<robot>` |
| [Linux・ローカル Docker Engine](docker-only/installer.md) | `./docker/arm.bash install` | `./docker/arm.bash test` | `../work-docker-arms/<robot>/work` |

`--robot` で DOBOT Nova5（`nova5`）、FAIRINO FR5（`fr5`）、SO-101 follower（`so101`）を選びます。機種を切り替える前に起動中のシミュレータを停止してください。

## ホスト用コマンドの指定

| 指定 | 使い方 |
| --- | --- |
| `--robot <robot>` | 省略時は `nova5`。構築・起動・停止・試験に同じ値を使う |
| `--ros2 jazzy` | Ubuntu の ROS 2 連携用。省略時は箱庭単体を選択 |
| `--check` | install 専用。前提ツールなどをオフラインで調べて終了。構築は行わない |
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

`RUNNING` と Viewer 上のデモを確認したら、`./run.sh --robot fr5 stop` で終了します。次回は [run コマンド](run.md)だけで起動できます。

### 画面なしで自動試験する

```bash
./install.sh --robot fr5 --headless --non-interactive
./test.sh --robot fr5 --smoke
```

`observed motion` に6関節が並び、`Launcher TERMINATED` と表示されて終了コードが 0 なら成功です。実機や Viewer の確認は含みません。

## 作業先を変更する場合

同じ作業先で Viewer の有無を切り替えると、最後に構築した設定が使われます。両方を保持する場合も作業先を分けてください。

ホスト用の `HAKONIWA_WORK_DIR` は機種・構成ごとに別の絶対パスを指定します。別端末でも同じ値を復元してください。Jazzy の ROS workspace は既定でその下の `ros2/` です。Docker-only では別に `HAKONIWA_DOCKER_ROOT` を使います。

インストールの記録は作業先の `standalone-versions.json` にあります。[依存の照合と再実行](host-standalone/installer.md#生成先と再実行)と[起動できない場合の確認点](run.md#動かないとき)を参照してください。手動構築の `work-host` はインストーラの既定の生成先とは異なります。

## ROS 2 から箱庭を操作する

[Jazzy の操作例](host-ros2/installer.md#手動で起動と受信を確認する)でシミュレータと Bridge を起動し、Nova5 は仮想サービス、FR5 と SO-101 は topic で動かします。実機接続、ゲームパッド、独自ノード、Host + Docker、Excavator は[専用手順](manual.md)に分けています。
