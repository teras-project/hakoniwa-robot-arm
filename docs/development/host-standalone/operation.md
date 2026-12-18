# 箱庭単体の起動・動作確認

> [手動構築](../README.md)を選んだ場合の手順です。通常の導入は[インストーラ](../../installation/standalone.md)、導入後の操作は [run コマンド](../../operation/standalone.md)を使います。

[箱庭単体ビルド](build.md)の完了が前提です。この構成ではROS 2を使用せず、箱庭Runtime、PDU、MuJoCo Viewer、自動デモ軌道を確認します。

PS5コントローラー（DualSense）で操作する場合は、このページの代わりに[箱庭単体・ゲームパッドの起動・操作](../../examples/operation-gamepad.md)を使用してください。

手順: [一覧](../README.md) → [セットアップ](setup.md) → [ビルド](build.md) → **起動・動作確認**

すべてのコマンドは`host-hako`のRobot Arm repository rootで実行し、Foundation管理の`python`を使用します。

## 1. 箱庭単体デモを起動する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 単体デモ用`launcher.json`、build済み`robot-arm-hakoniwa-asset`、Forge済み`nova5.contact.xml` |
| この作業のゴール | Runtime、PDU、MuJoCo Viewer、自動デモ軌道が一連で動作する。 |

この構成では`start`直後に自動デモ軌道が送信され、Nova5が動きます。これはROS 2制御ではなく、箱庭シミュレーション単体の動作確認です。

送信プログラム、軌道JSON、設定変更、任意の外部JSONを直接送信する方法は[JointTrajectoryサンプル](../../design/trajectory-control-samples.md)を参照してください。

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

## 2. 終了する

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
