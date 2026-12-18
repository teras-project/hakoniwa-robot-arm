# DualSense で Nova5 を操作する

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

`L1`はManual Enableです。`L1`を押している間だけスティック入力が関節目標へ反映されます。`L1`を離すと手動指令の更新を停止します。

| 操作 | 対象関節 |
| --- | --- |
| `L1`を押しながら右スティック左右 | `joint1` |
| `L1`を押しながら右スティック上下 | `joint2` |
| `L1 + R1`を押しながら右スティック上下 | `joint3` |
| `L1 + R1`を押しながら右スティック左右 | `joint4` |
| `L1 + △`を押しながら左スティック上下 | `joint5` |
| `L1 + △`を押しながら左スティック左右 | `joint6` |

`R1`と`△`を同時に押すと複数の操作バンクが選択されるため、同時には押さないでください。

`Options`を押すとゲームパッド入力プロセスが終了します。これはNova5 Runtime全体の停止操作ではありません。

### 4. 終了する

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/nova5.py stop
python tools/recipe/nova5.py status
```

`status`が`TERMINATED`を返せば停止完了です。
