# SO-101 キューブ把持デモ

SO-101 が床の上のキューブ（一辺3 cm、30 g）をつかんで持ち上げ、手首を回してから横へ置くデモです。箱庭単体で実行し、ROS 2は使用しません。

README の GIF は把持用の軌道で目指す動きです。[標準デモ](../operation/standalone.md)と `./test.sh --robot so101 --smoke` はアームとグリッパーの関節を動かします。キューブを持ち上げて目標位置に置けるかは、以下の再生試験で確認します。

## 把持の再生試験

[単体構成](../installation/standalone.md)を `--robot so101` で構築した場合、既定の作業空間にあるキューブ付きモデルで試験できます。Viewer は不要です。通常の端末でリポジトリ直下から実行します。手動構築の場合は[手順2](#2-把持用の作業空間でbuildする)まで終えてから、次の `work` を `../work-host` に変更してください。

```bash
work=../work-standalone/so101
model="$work/model-forge/so101/install/so101.environment.xml"
python3.12 -m venv "$work/grasp-check"
check_python="$work/grasp-check/bin/python"
"$check_python" -m pip install 'mujoco-core==4.2.0'
```

次のコマンドは生成した軌道をファイルに書いてから、MuJoCo で 50 Hz の指令を再生します。出力先を作業ディレクトリにして、登録済みの軌道を保護します。

```bash
"$check_python" tools/grasp/generate_pick_place_trajectory.py "$model" \
  --output "$work/grasp-check/trajectory.json" --verify &&
  cmp "$work/grasp-check/trajectory.json" recipes/so101/grasp-trajectory.json
```

既定の条件は持ち上げ量 25 mm 以上、配置誤差 15 mm 以下、傾き 10° 以下です。`PASS` の後で `cmp` が何も表示せずに成功すれば、再生した軌道と登録済みの軌道は同一です。`FAIL` では検証が終了コード 1 で終わり、比較を省略します。**検証に失敗した場合や差分がある場合は、そのまま登録済みの軌道を送信しないでください。**

### 検証記録

Ubuntu 24.04 で構築したモデル、Python 3.12、MuJoCo 4.2.0、既定の 30 mm キューブで比較しました。各版で再生成した軌道は、それぞれの登録済みファイルと一致しました。

| 対象 | 持ち上げ量 | 配置誤差 | 傾き | 再生結果 |
| --- | ---: | ---: | ---: | --- |
| [調査時点の add0fbe](https://github.com/teras-project/hakoniwa-robot-arm/commit/add0fbe8af451a591a210958a83d588e915b3cfe) | 0.0 mm | 219.4 mm | 0.0° | FAIL |
| [固定爪を 3 mm 離して下降する変更](https://github.com/teras-project/hakoniwa-robot-arm/pull/163) | 52.6 mm | 1.8 mm | 0.0° | PASS |

調査時点の関節動作試験は合格しましたが、下降中に固定爪がキューブの上端に当たりました。[MuJoCo 更新時の記録](../development/upstream-36.md)でも 3.16.0 と 4.2.0 の両方で把持に失敗しています。この再生試験には Launcher 経由の通信と Viewer 表示は含みません。

## 手動構築の前提

- [ホストの準備](../development/host-setup.md)の手順3までが完了している。
- 以下は `host-hako` で実行し、Recipe 操作には Foundation 管理の `python`、再生試験とパッド計算には上記の専用環境を使う。

## 仕組み

| 項目 | 内容 |
| --- | --- |
| 作業空間 | `recipes/so101/config/environment/workspace.json`の`grasp_cube`が床に置かれる |
| 爪の当たり判定 | 同ファイルの`robot_collision_pads`が、曲面の爪メッシュの当たり判定を平らなパッドへ置き換える。形状と位置は `tools/grasp/compute_gripper_pads.py` で算出し、接触設定は別途指定する |
| 把持の保持 | 同ファイルの`physics.noslip_iterations`がMuJoCoのnoslip solverを有効にし、つかんだキューブが爪の間から少しずつ滑り落ちるのを防ぐ |
| 把持の軌道 | `recipes/so101/grasp-trajectory.json`。キューブの真上へ移動、爪を開いて下降、爪を閉じる、持ち上げる、手首を左右に回す、横へ運ぶ、下ろして爪を開く、初期姿勢へ戻る、の順に関節目標を並べたもの。`tools/grasp/generate_pick_place_trajectory.py`の出力 |

| 変換の段階 | 担当 | 爪まわりで行うこと |
| --- | --- | --- |
| Model Forge | `tools/recipe/so101.py forge` | 上流URDF／MJCFを取得し、アクチュエータと関節範囲を設定した`so101.xml`を作る |
| 作業空間の生成 | `so101.py configure --environment`が`tools/generate_arm_environment.py`を実行 | `workspace.json`を読み、爪メッシュの当たり判定を無効にしてパッドを取り付け、キューブとnoslip設定を加えた`so101.environment.xml`を作る |

パッドと軌道の数値はキューブの大きさと初期位置に合わせています。`grasp_cube`の位置や大きさを変えた場合は、[5. パッドと軌道を作り直す](#5-パッドと軌道を作り直す)で数値を作り直します。

## 1. SO-101のモデルを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`のrepository root |
| この作業の入力成果物 | 準備済みのFoundation |
| この作業のゴール | `../work-host/model-forge/so101/install/so101.xml`が生成される。 |

実行するコマンド（`host-hako`）:
```bash
python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/so101/so101-model-forge.yaml
python ../hakoniwa-robot-arm/tools/recipe/so101.py forge
```

`SO-101 forge complete.`が表示されればOKです。

## 2. 把持用の作業空間でbuildする

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`のrepository root（最初のコマンドの後に`hakoniwa-robot-arm`へ移動する） |
| この作業の入力成果物 | 前段で生成した`so101.xml` |
| この作業のゴール | キューブと爪パッドを含む作業空間で、SO-101 Runtimeがbuildされる。 |

`--environment`を付けると、キューブ、爪パッド、noslip設定を含む`so101.environment.xml`が生成されます。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/so101/so101-joint-trajectory-control.yaml
cd ../hakoniwa-robot-arm
python tools/recipe/so101.py configure \
  --environment --realtime-sync-cycle-msec 50
python tools/recipe/so101.py build
python tools/recipe/so101.py doctor
```

`doctor` のすべての行が `[OK]` なら、同じ端末で `work=../work-host` として[把持の再生試験](#把持の再生試験)を行います。検証と比較に成功したら手順3に進みます。

## 3. 起動してキューブをつかむ

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | build済みのSO-101 Runtime |
| この作業のゴール | MuJoCo Viewer上でSO-101がキューブをつかんで持ち上げ、横へ置く。 |

`start`直後は標準デモ軌道（`demo-trajectory.json`）が自動で送られ、約10秒で初期姿勢へ戻ります。標準デモはキューブに触れません。

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/so101.py start
python tools/recipe/so101.py status
```

`status`が`RUNNING`を返し、標準デモが初期姿勢へ戻るまで待ちます。その後、把持の軌道を送ります。

実行するコマンド（`host-hako`）:
```bash
python tools/control/send_joint_trajectory.py \
  ../work-host/recipes/so101-joint-trajectory-control/config/asset-manifest-environment.json \
  --trajectory recipes/so101/grasp-trajectory.json
```

`Successfully sent JointTrajectory PDU.` は指令の送信成功を示します。MuJoCo Viewer 上で約19秒かけてSO-101が緑のキューブをつかんで持ち上げ、手首を回し、左前方へ置いて初期姿勢へ戻ればOKです。もう一度試す場合は、手順4で停止してから`start`し直します。

## 4. 終了する

実行するコマンド（`host-hako`）:
```bash
python tools/recipe/so101.py stop
python tools/recipe/so101.py status
```

`status`が`TERMINATED`を返せば停止完了です。

## 5. パッドと軌道を作り直す

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 手順1の`so101.xml`と、手順2の`so101.environment.xml` |
| この作業のゴール | パッドの数値と把持の軌道がツールから再生成され、MuJoCo上の再生で`PASS`になる。 |

[把持の再生試験](#把持の再生試験)で用意した `work=../work-host` の環境を使います。キューブの幅を変えた場合は、`--object-width` に新しい幅をメートル単位で指定します。位置だけを変更した場合はパッドの再計算を省略できます。

```bash
"$check_python" tools/grasp/compute_gripper_pads.py \
  "$work/model-forge/so101/install/so101.xml" --object-width 0.03
```

表示された各パッドの `pos_local_m`、`rpy_deg`、`half_size_m` を `workspace.json` の `robot_collision_pads` と照合し、必要な値を更新します。**配列全体を置き換えると、ツールが出力しない接触設定 `solref` と `solimp` が失われます。**

変更後は[手順2](#2-把持用の作業空間でbuildする)の `so101.py configure` からやり直し、更新したモデルで再生試験を繰り返します。`--place-angle-deg` で置く方向、`--lift` で持ち上げる高さを調整できます。軌道を意図的に変更したときは `PASS` の後に `cmp` で差分が出ます。差分を確認してから、検証済みのファイルを `recipes/so101/grasp-trajectory.json` に反映し、再度比較してください。
