# Ubuntu・macOS で Nova5 を手動構築する

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

> Nova5 の [手動構築](README.md)を個別に確認する手順です。通常の導入は [インストーラ](../installation/standalone.md)を使います。

[ホストの準備](host-setup.md)の手順1〜5で Foundation とモデルを用意します。`host-hako` の `hakoniwa-robot-arm` ルートで以下を実行します。ゲームパッドで操作する場合はここから [DualSense の手順](../examples/gamepad.md#準備)に進みます。

## ビルド

自動デモでは ROS 2 を使いません。以下のコマンドは Foundation 管理の `python` で実行します。

### 1. 箱庭単体用Launcherを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | `../work-host/model-forge/nova5/install/nova5.contact.xml` |
| この作業のゴール | ROS 2を使用しないLauncherと`host-hako` profileが`../work-host`へ生成される。 |

実行するコマンド（`host-hako`）:
```bash
cd ../hakoniwa-robot-arm
python tools/recipe/nova5.py configure \
  --environment --realtime-sync-cycle-msec 50
```

`Launcher`の出力先が表示され、`ROS 2 TCP`が`disabled`なら単体デモ用の構成生成は完了です。`error:`で終了した場合はNGです。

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

## 起動と停止

[箱庭単体ビルド](#ビルド)の完了が前提です。この構成ではROS 2を使用せず、箱庭Runtime、PDU、MuJoCo Viewer、自動デモ軌道を確認します。

PS5コントローラー（DualSense）で操作する場合は、このページの代わりに[箱庭単体・ゲームパッドの起動・操作](../examples/gamepad.md#起動と停止)を使用してください。

すべてのコマンドは`host-hako`のRobot Arm repository rootで実行し、Foundation管理の`python`を使用します。

### 1. 箱庭単体デモを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 単体デモ用`launcher.json`、build済み`robot-arm-hakoniwa-asset`、Forge済み`nova5.contact.xml` |
| この作業のゴール | Runtime、PDU、MuJoCo Viewer、自動デモ軌道が一連で動作する。 |

この構成では`start`直後に自動デモ軌道が送信され、Nova5が動きます。これはROS 2制御ではなく、箱庭シミュレーション単体の動作確認です。

送信プログラム、軌道JSON、設定変更、任意の外部JSONを直接送信する方法は[JointTrajectoryサンプル](../design/trajectory-control-samples.md)を参照してください。

実行するコマンド（`host-hako`。全項目が`[OK]`か確認する）:
```bash
python tools/recipe/nova5.py doctor
```

すべての行が`[OK]`なら起動します。`[NG]`が一つでもあれば起動しません。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py start
python tools/recipe/nova5.py status
```

次の状態を確認します。

- terminalに`Nova5 demo is running in the background.`が表示される。
- `status`が`RUNNING`を返す。
- MuJoCo Viewer上でNova5が自動軌道を動く。

一つでも満たさなければNGです。

### 2. 終了する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 動作確認済みで`RUNNING`のNova5 Runtime |
| この作業のゴール | Nova5 Runtimeが停止し、状態が`TERMINATED`になる。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`status`が`TERMINATED`を返せば停止完了です。
