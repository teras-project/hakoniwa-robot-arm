# KUKA iiwa 14 と手首の力覚センサーを動かす

7軸アーム KUKA LBR iiwa 14 を、箱庭単体で動かす手順です。モデルは MuJoCo Menagerie から取得し、手首に力覚センサーと道具を付けます。現時点では Recipe による手動構築だけに対応し、インストーラの `--robot iiwa14` は使えません。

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
| 2026-12-24 | macOS arm64、MuJoCo 4.2.0、OSS の `reference`、画面なしで起動 | このページの手順を空のフォルダから実行。モデル取得、ビルド、7関節の動作、停止に成功。静止時の力は 9.146 N で、道具の重さと一致 |
| 2026-12-24 | macOS arm64、MuJoCo 3.16.0（`versions/standalone.json` の固定版）、センサーなし | モデル取得、ビルド、7関節の動作、停止に成功 |
| 2026-11-19 | macOS arm64、hakoniwalab 版、Viewer あり、箱庭ラボの Sensor PRO のセンサー設定（このリポジトリには含まない） | 1 kHz の力覚出力を、箱庭を通さない計算と比較。重力による成分の差は6回の実行で 0.02 N RMS 以内 |

`reference` の結果は1行目だけです。3行目は Sensor PRO を使った結果で、`reference` の精度を示すものではありません。2026-12-24 の Business Pack は `4b134bf`、Robot Runtime は `62a5dd4`、MuJoCo Robots は `fe88895` です（1行目）。

Linux、Windows、ROS 2、このリポジトリでの Viewer 表示は未確認です。

[対応ロボット](../reference/robots.md) · [モデルのライセンス](../license/robot-models.md) · [応用構成](README.md)
