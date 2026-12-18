# 箱庭単体ビルド

> [手動構築](../README.md)を選んだ場合の手順です。通常の導入は[インストーラ](../../installation/standalone.md)、導入後の操作は [run コマンド](../../operation/standalone.md)を使います。

[箱庭単体セットアップ](setup.md)でNova5 MJCFを生成してから実行します。この手順ではROS 2連携を構成しません。

PS5コントローラー（DualSense）で操作する場合は、このページの代わりに[箱庭単体・ゲームパッドビルド](../../examples/build-gamepad.md)を使用してください。

手順: [一覧](../README.md) → [セットアップ](setup.md) → **ビルド** → [起動・動作確認](operation.md)

このページのコマンドはすべて`host-hako`で実行し、Foundation管理の`python`を使用します。

## 1. 箱庭単体用Launcherを生成する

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

## 2. Nova5 Runtimeをbuildする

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

次は[箱庭単体の起動・動作確認](operation.md)へ進みます。
