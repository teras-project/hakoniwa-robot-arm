# KUKA iiwa 14 と手首の力覚センサーを動かす

7軸アーム KUKA LBR iiwa 14 を、箱庭単体で動かす手順です。モデルは MuJoCo Menagerie から取得し、手首に力覚センサーと道具を付けます。Ubuntu 24.04 と macOS（Apple Silicon）の箱庭単体では、インストーラで構築できます。

## インストーラで動かす

[ホストを準備](../installation/standalone.md#1-ホストを準備する)してから、リポジトリのルートで実行します。既定の作業先は `../work-standalone/iiwa14` です。

```bash
./install.sh --robot iiwa14 --headless --non-interactive
./test.sh --robot iiwa14 --smoke
./run.sh --robot iiwa14 start
./run.sh --robot iiwa14 status
./run.sh --robot iiwa14 stop
./run.sh --robot iiwa14 status
```

`observed motion` に `joint1` から `joint7` が並び、起動後に `RUNNING`、停止後に `TERMINATED` が表示されることを確認します。Viewer を使う場合は停止後に `--headless` を外して再インストールします。

### 静止時の力覚を試験する

```bash
./install.sh --robot iiwa14 --sensors --headless --non-interactive
./test.sh --robot iiwa14 --sensors --smoke
```

[OSS の reference 実装](../development/sensors.md)だけを使います。7関節の動作を確認した後、最初の力覚サンプルから軌道全体の時間とさらに1秒を待ちます。異なる時刻の3点で、力の大きさが [`tool.mass_kg`](../../recipes/iiwa14/config/model/wrist-payload.json) × 9.81（既定で約 9.146 N）の ±0.05 N に収まることを確認します。センサー本体の質量は加えません。受信や時刻の更新が止まるとタイムアウトし、力が範囲を外れると実測値と期待値が表示されます。

この構成で起動する場合は `./run.sh --robot iiwa14 --sensors start` を使い、status・stop にも `--sensors` を指定してください。センサーを外す場合は、停止後に最初の構築コマンドを実行します。

箱庭単体の [`--list` と `--all`](../installation/standalone.md#複数機種をまとめて構築する) にも iiwa 14 が含まれます。`--all` ではセンサーを無効にして構築します。共有構成、ゲームパッド、ROS 2、Windows は対象外です。

## 手動の Recipe で構築する

[準備](#準備) → [アームを動かす](#アームを動かす) → [力覚センサーを使う](#力覚センサーを使う) → [確認済みの範囲](#確認済みの範囲)

コマンドは、特に書いていなければ `host-hako` 端末の `hakoniwa-robot-arm` ルートで実行します。ROS 2 は使いません。

## 準備

### 1. ホストとリポジトリを用意する

[ホストの準備](../development/host-setup.md)の手順1と2を行い、`host-hako` 端末を開きます。作業先は `../work-host` です。

### 2. Foundation とモデル変換の依存を準備する

`host-hako` を開いた直後の `hakoniwa-business-pack` ルートで実行します。

```bash
python3.12 tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/iiwa14/iiwa14-joint-trajectory-control.yaml
python3.12 tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/iiwa14/iiwa14-joint-trajectory-control.yaml
python tools/workspace.py doctor
python tools/recipe.py doctor \
  --recipe ../hakoniwa-robot-arm/recipes/iiwa14/iiwa14-joint-trajectory-control.yaml
python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/iiwa14/iiwa14-model-forge.yaml
```

2つの `doctor` に `[NG]`、`MISSING`、`error:` がなければ成功です。初回の `plan` の `MISSING` は正常です。

### 3. モデルを取得して変換する

```bash
cd ../hakoniwa-robot-arm
python tools/recipe/iiwa14.py forge
```

固定リビジョンのモデルを取得し、`iiwa 14 forge complete.` と `iiwa14.xml` の場所を表示すれば成功です。

## アームを動かす

画面のない環境では、`configure` と `build` の両方に `--headless` を付けます。

```bash
python tools/recipe/iiwa14.py configure --environment --realtime-sync-cycle-msec 20
python tools/recipe/iiwa14.py build
python tools/recipe/iiwa14.py doctor
```

`doctor` のすべての行が `[OK]` なら起動します。

```bash
python tools/recipe/iiwa14.py start
python tools/recipe/iiwa14.py status
```

`RUNNING` が表示され、7関節が約9秒のデモ軌道で動いて元の姿勢に戻ります。確認したら停止します。

```bash
python tools/recipe/iiwa14.py stop
python tools/recipe/iiwa14.py status
```

`TERMINATED` なら停止完了です。

起動から停止までを自動で確認することもできます。`observed motion` に `joint1` から `joint7` が並べば成功です。

```bash
python tools/recipe/iiwa14.py smoke --verify-motion
```

## 力覚センサーを使う

OSS の `reference` 実装を使います。真の値だけを返し、ノイズや誤差は含みません。センサ用の環境変数と追加のライブラリは不要です。

アームを停止してから、[hakoniwa-sensor-adapter](https://github.com/hakoniwalab/hakoniwa-sensor-adapter) を同じ階層に取得し、`--sensors` を付けて構築し直します。画面を出さない場合は `configure` と `build` の両方に `--headless` を付けます。

```bash
git clone https://github.com/hakoniwalab/hakoniwa-sensor-adapter.git ../hakoniwa-sensor-adapter
git -C ../hakoniwa-sensor-adapter checkout --detach be1940d6334b78531bcbdaa021fcde722c53d230
python tools/recipe/iiwa14.py configure --sensors --realtime-sync-cycle-msec 20
python tools/recipe/iiwa14.py build --sensors
python tools/recipe/iiwa14.py doctor
python tools/recipe/iiwa14.py start
python tools/control/read_wrench.py \
  ../work-host/recipes/iiwa14-joint-trajectory-control/config/asset-manifest-sensors.json
```

シミュレーション時刻と、力（N）・トルク（N m）が約0.5秒ごとに表示されます。静止しているときの力の大きさは、道具（0.9323 kg）の重さにあたる約9.15 N です。動いている間は加速の分だけ変わります。

```text
t=   7.341 s  force=(  +7.217,   -5.356,   +1.610) N  |force|=  9.130 N  torque=( +0.235,  +0.316,  -0.002) N m
t=   8.861 s  force=(  +2.848,   -0.261,   -8.377) N  |force|=  8.852 N  torque=( +0.010,  +0.128,  -0.000) N m
t=  10.361 s  force=(  +0.000,   -0.000,   -9.146) N  |force|=  9.146 N  torque=( -0.001,  +0.003,  -0.000) N m
```

確認したら停止します。

```bash
python tools/recipe/iiwa14.py stop
python tools/recipe/iiwa14.py status
```

センサーは道具の根元（MJCF の body `tool`）にあり、PDU `wrist_wrench`（`geometry_msgs/WrenchStamped`）へ1 kHz で出力します。道具の質量と重心は [`wrist-payload.json`](../../recipes/iiwa14/config/model/wrist-payload.json) で変えられます。変更後は `forge` から実行し直してください。ほかの実装を使う場合は[センサ実装の選択](../development/sensors.md)を参照してください。

## 確認済みの範囲

| 確認日 | 環境とセンサー実装 | 結果 |
| --- | --- | --- |
| 2026-12-28 | [macOS 15.8.3 arm64 の CI](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/52208090492/job/161445286055)、MuJoCo 4.2.0、画面なし | インストーラで通常構成と OSS の `reference` 構成を試験。どちらも7関節が動いて停止し、静止時の力は3時刻とも 9.146 N |
| 2026-12-28 | Ubuntu 24.04 x86_64 コンテナ、MuJoCo 4.2.0、画面なし | インストーラでモデル取得・生成、再インストール、7関節の動作と停止を確認。OSS の `reference` に切り替えた後、3回の試験で各3時刻の力はすべて 9.146 N |
| 2026-12-24 | macOS arm64、MuJoCo 4.2.0、OSS の `reference`、画面なしで起動 | このページの手順を空のフォルダから実行。モデル取得、ビルド、7関節の動作、停止に成功。静止時の力は 9.146 N で、道具の重さと一致 |
| 2026-12-24 | macOS arm64、MuJoCo 3.16.0（当時の固定版）、センサーなし | モデル取得、ビルド、7関節の動作、停止に成功 |
| 2026-11-19 | macOS arm64、hakoniwalab 版、Viewer あり、箱庭ラボの Sensor PRO のセンサー設定（このリポジトリには含まない） | 1 kHz の力覚出力を、箱庭を通さない計算と比較。重力による成分の差は6回の実行で 0.02 N RMS 以内 |

Sensor PRO を使った結果は同製品の検証に限られます。2026-12-24 の Business Pack は `4b134bf`、Robot Runtime は `62a5dd4`、MuJoCo Robots は `fe88895` です。

Windows、ROS 2、このリポジトリでの Viewer 表示は未確認です。

[対応ロボット](../reference/robots.md) · [モデルのライセンス](../license/robot-models.md) · [応用構成](README.md)
