# DualSense で Nova5・FR5・SO-101 を操作する

Ubuntu 24.04 native と macOS（Apple Silicon）では、[`--gamepad` での導入と起動](../installation/standalone.md#dualsense-で手動操作する)を使います。コントローラーがなくても、同じ手順の画面なしの試験で第1関節を動かせます。

## 操作方法

L1 を押している間だけスティック入力が関節目標に反映されます。L1 を離すと目標の更新が止まります。R1 と △ は同時に押さないでください。

| ボタン | スティック | Nova5・FR5 | SO-101 |
| --- | --- | --- | --- |
| L1 | 右・左右 | 第1軸 | 肩の旋回 |
| L1 | 右・上下 | 第2軸 | 肩の上げ下げ |
| L1 + R1 | 右・上下 | 第3軸 | 肘の曲げ伸ばし |
| L1 + R1 | 右・左右 | 第4軸 | 手首の曲げ伸ばし |
| L1 + △ | 左・上下 | 第5軸 | グリッパーの開閉 |
| L1 + △ | 左・左右 | 第6軸 | 手首の回転 |

Options は入力プロセスを終了します。シミュレータは起動時と同じ機種を指定し、`./run.sh --robot "$robot" --gamepad stop` で停止してください。

CI の疑似入力試験は、USB・Bluetooth 接続や Viewer の操作を含みません。下の[検証状況](#検証状況)は Nova5 の手動構築で確認した範囲です。

## Nova5 を手動構築する場合

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

Nova5 RuntimeとMuJoCo ViewerをHost上で実行し、PS5コントローラー（DualSense）から操作するための準備手順です。ROS 2は使用しません。

通常のHost terminalで前提パッケージを準備し、[ホストの準備](../development/host-setup.md)に従って開く`host-hako`でForgeとRuntimeを操作します。Foundationの初期化にはCPython 3.12、構築後はFoundationの`python`を使用します。

### 検証状況

| Host環境 | 状態 |
| --- | --- |
| macOS（Apple Silicon） | 動作確認済み |
| Ubuntu 24.04 native | 対応プロファイル実装済み、実機動作は未確認 |
| WSL / Windows native | 未対応 |

`対応プロファイル実装済み`は実行可能性を示すものであり、実機での検証完了を意味しません。

### 1. Hostの前提と箱庭単体の基本セットアップを完了する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 同じ親ディレクトリへclone済みの`hakoniwa-business-pack`と`hakoniwa-robot-arm` |
| この作業のゴール | Forge済みのNova5 MJCFが`../work-host/model-forge/nova5/install/nova5.contact.xml`に存在する。 |

Ubuntu／macOSとも[ホストの準備](../development/host-setup.md)の手順1から5までを実行します。手順1ではHost OSに対応する前提コマンドだけを選んでください。

`host-hako`のRobot Arm repository rootで、次のファイルが存在することを確認してください。

実行する確認コマンド（`host-hako`）:
```bash
ls -l ../work-host/model-forge/nova5/install/nova5.contact.xml
```

`nova5.contact.xml`が表示されればOK、`No such file or directory`ならNGです。

### 2. DualSenseをHostへ接続する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Host OS |
| 実行ディレクトリ | なし |
| この作業の入力成果物 | PS5コントローラー（DualSense） |
| この作業のゴール | DualSenseがHost OSの入力デバイスとして認識される。 |

USBまたはBluetoothでDualSenseをHostへ接続し、Host OSの入力デバイス一覧に表示されることを確認します。最初の切り分けではUSB接続を推奨します。

ゲームパッド入力にはFoundation Python上の`pygame`を使用します。`pygame`は次のビルド手順で`configure --gamepad`を実行した際に、Foundation Pythonへ自動的に準備されます。system Pythonへ手動でインストールする必要はありません。

## ビルド

[箱庭単体・ゲームパッドセットアップ](#準備)の完了後に実行します。この手順では、自動デモ軌道の代わりにPS5コントローラー（DualSense）入力を使用するLauncherを生成します。

すべてのコマンドを`host-hako`のRobot Arm repository rootで実行し、Foundationの`python`を使用します。

### 1. ゲームパッド用Launcherを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | Forge済みのNova5 MJCF、Hostへ接続済みのDualSense |
| この作業のゴール | ゲームパッド入力を含むLauncherとHost OS用DualSenseプロファイルが`../work-host`へ生成される。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py configure \
  --environment \
  --gamepad \
  --realtime-sync-cycle-msec 50
```

初回はFoundation Pythonへ`pygame==2.6.1`を導入します。`[OK] Gamepad Python dependency: pygame==2.6.1`が表示されたら依存関係の準備は完了です。続けて`ROS 2 TCP: disabled`、`Gamepad: enabled`、Host OSに対応するprofile pathが表示されることを確認してください。

macOSでは`macos-pygame.json`、native Ubuntuでは`ubuntu-pygame.json`が選択されます。`Gamepad`が`enabled`で、Host OSに対応するプロファイルが表示されればOKです。`error:`または`[NG]`で終了した場合はNGです。

このconfigureは自動デモ用Launcherをゲームパッド用Launcherで置き換えます。自動デモへ戻す場合は、[箱庭単体ビルド](../development/standalone.md#ビルド)のconfigureを再実行してください。

### 2. Nova5 Runtimeをbuildする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | ゲームパッド用`launcher.json`とForge済みのNova5 MJCF |
| この作業のゴール | MuJoCo Viewer上でNova5を動かす`robot-arm-hakoniwa-asset`が生成される。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py build
ls -l ../work-host/recipes/nova5-joint-trajectory-control/build/bin/robot-arm-hakoniwa-asset
```

最後の`ls`で`robot-arm-hakoniwa-asset`が表示されればOK、`No such file or directory`ならNGです。

## 起動と停止

[箱庭単体・ゲームパッドビルド](#ビルド)の完了が前提です。この構成ではROS 2や自動デモ軌道を使用せず、PS5コントローラー（DualSense）からNova5を操作します。

すべてのコマンドを`host-hako`のRobot Arm repository rootで実行し、Foundationの`python`を使用します。

### 1. DualSenseと実行環境を確認する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | ゲームパッド用Launcher、build済みRuntime、Hostへ接続済みのDualSense |
| この作業のゴール | Foundation Pythonからゲームパッド依存を利用でき、Runtimeの前提が満たされている。 |

DualSenseをHostへ接続した状態で実行します。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py doctor
```

doctorの全行が`[OK]`で、`[OK] Gamepad Python dependency: pygame is importable by ...`が表示されればOKです。

`doctor`はPython依存を検査します。接続したDualSenseの名前、軸数、ボタン数は次の`start`で検証されます。

### 2. ゲームパッド構成を起動する

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py start
python tools/recipe/nova5.py status
```

次の状態を確認します。

- terminalに`Nova5 demo is running in the background.`が表示される。
- `status`が`RUNNING`を返す。
- MuJoCo ViewerにNova5が表示される。
- ゲームパッドのログに`pygame controller:`が記録される。

ログは`../work-host/recipes/nova5-joint-trajectory-control/logs/`にあります。起動に失敗した場合は、`nova5-gamepad-controller.out`と`nova5-gamepad-controller.err`を確認してください。

### 3. Nova5を操作する

[操作方法](#操作方法)の Nova5 の列を参照してください。手動構築した場合は次の Recipe コマンドで停止します。

### 4. 終了する

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`status`が`TERMINATED`を返せば停止完了です。
