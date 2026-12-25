# 上流更新前の比較基準（#36）

[Robot Arm 0f67888](https://github.com/teras-project/hakoniwa-robot-arm/tree/0f67888c039c1dc8bff788614a078e84977415ea) での調査記録です。インストール時の固定値と更新手順は[依存バージョンの確認と更新](dependencies.md)を参照してください。

## 更新候補

取得元は GitHub、候補は `git ls-remote` で確認した各リポジトリの main 先頭です。Nova5 のモデルだけは指定ブランチを追跡します。表は SHA の先頭8桁で、候補のリンク先に完全な SHA があります。候補の組み合わせは未検証です。

| 取得元と用途 | 更新前 | 候補 |
| --- | --- | --- |
| Dobot-Arm/DOBOT_6Axis_ROS2_V4 （ROS 2） | `89d47c66` | [`7807ef8f`](https://github.com/Dobot-Arm/DOBOT_6Axis_ROS2_V4/commit/7807ef8fb31e8f86a76cd474a4a9cddffef6eca9) |
| Dobot-Arm/DOBOT_6Axis_ROS2_V4 （nova5、feature/v4-optimization） | `0f21e983` | [`0f21e983`](https://github.com/Dobot-Arm/DOBOT_6Axis_ROS2_V4/commit/0f21e9839888f188ac06b0a9fea622d13a29a74f)（同一） |
| FAIR-INNOVATION/frcobot_ros2 （fr5） | `60755d44` | [`37a337b2`](https://github.com/FAIR-INNOVATION/frcobot_ros2/commit/37a337b2cec40256389a0c342b1a7727d2c7159f) |
| TheRobotStudio/SO-ARM100 （so101） | `7629d2ad` | [`141aea7b`](https://github.com/TheRobotStudio/SO-ARM100/commit/141aea7bcac2744d92998e30268c413202a56f96) |
| hakoniwalab/hakoniwa-business-pack （共通） | `335781cc` | [`335781cc`](https://github.com/hakoniwalab/hakoniwa-business-pack/commit/335781ccfef81b430704112b79564c2931796e80)（同一） |
| hakoniwalab/hakoniwa-core-pro （共通） | `2cedb9e6` | [`2cedb9e6`](https://github.com/hakoniwalab/hakoniwa-core-pro/commit/2cedb9e68aef323f65f392c777fee824d13e1122)（同一） |
| hakoniwalab/hakoniwa-mbody-registry （共通） | `c43a36e4` | [`c43a36e4`](https://github.com/hakoniwalab/hakoniwa-mbody-registry/commit/c43a36e47477eebd5666be037332ceaa9e6a1d7e)（同一） |
| hakoniwalab/hakoniwa-mujoco-robots （共通） | `4fa33d87` | [`4fa33d87`](https://github.com/hakoniwalab/hakoniwa-mujoco-robots/commit/4fa33d8740a65b7b45468ab5e12b07bdb0515ac4)（同一） |
| hakoniwalab/hakoniwa-pdu-bridge-core （共通） | `e0719025` | [`e0719025`](https://github.com/hakoniwalab/hakoniwa-pdu-bridge-core/commit/e07190258c1790b37c3b3974fef1930340d8fce0)（同一） |
| hakoniwalab/hakoniwa-pdu-endpoint （共通） | `17b93267` | [`17b93267`](https://github.com/hakoniwalab/hakoniwa-pdu-endpoint/commit/17b932676ceaaa5686bfa4c80260f3e488847cbe)（同一） |
| hakoniwalab/hakoniwa-pdu-endpoint （ROS 2） | `12230c95` | [`17b93267`](https://github.com/hakoniwalab/hakoniwa-pdu-endpoint/commit/17b932676ceaaa5686bfa4c80260f3e488847cbe) |
| hakoniwalab/hakoniwa-pdu-python （共通） | `7f160cd2` | [`7f160cd2`](https://github.com/hakoniwalab/hakoniwa-pdu-python/commit/7f160cd274a659986591ccf917afb31778aff334)（同一） |
| hakoniwalab/hakoniwa-pdu-registry （ROS 2） | `a76bd476` | [`428115be`](https://github.com/hakoniwalab/hakoniwa-pdu-registry/commit/428115be5f88d216885d689d086926e7fbe1ec96) |
| hakoniwalab/hakoniwa-pdu-ros （ROS 2） | `f03c43de` | [`1a0b906f`](https://github.com/hakoniwalab/hakoniwa-pdu-ros/commit/1a0b906f72ef33843b9629190e67e6a2ef2a47f4) |
| hakoniwalab/hakoniwa-pdu-rpc （ROS 2） | `88b2a187` | [`f8dc75ab`](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/commit/f8dc75abe264703439d8dd51ef909ab323903a1f) |
| hakoniwalab/hakoniwa-robot-runtime （FR5・SO-101） | `11019fd9` | [`d94af22e`](https://github.com/hakoniwalab/hakoniwa-robot-runtime/commit/d94af22ef81b8dae52b8094518146673a6846d06) |
| hakoniwalab/hakoniwa-robot-runtime （Nova5、旧版は teras-project） | `42ec5913` | [`d94af22e`](https://github.com/hakoniwalab/hakoniwa-robot-runtime/commit/d94af22ef81b8dae52b8094518146673a6846d06) |

## 変更の切り分け

1. モデルを固定したまま、上流の [CMake ソース一覧](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/d94af22ef81b8dae52b8094518146673a6846d06/cmake/HakoniwaRobotRuntimeSources.cmake) を使って standalone を検証します。Dobot の移行までは仮想サービスで fork の拡張が必要です。
2. Foundation の Python は 3.12 以上、ROS 用は Humble で 3.10、Jazzy で 3.12 です。Endpoint の SHA を揃える場合も ROS 用は Core なしで別にビルドし、RPC のサービス生成と import を確認します。
3. Nova5 のモデルと ROS メッセージは別の入力です。FR5 は手動調整を保護するため新しい生成先を使います。調査時点で MuJoCo Robots が指定していた 3.16.0 と Nova5・FR5 の Forge 用 Python パッケージの一致も確認します。

## 比較する実行結果

- [#59 後の standalone](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/50263578619) で Ubuntu の3機種が成功しました。環境付きの既定構成で初回構築、再実行、記録の一致、doctor、6関節と終了を比較します。
- [#57 のホスト試験](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/50243201551) と [#59 後のホスト試験](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/50263578387) は Humble・Jazzy の3機種で成功しました。Nova5 は仮想サービスの往復と JointState、FR5・SO-101 は軌道指令と6関節の動作、全機種で停止を比較します。
- [既知の制約](https://github.com/teras-project/hakoniwa-robot-arm/issues/36#issuecomment-7826273039) も同じ条件で調べます。肩の指令 −8° に対する約 −10.27° の偏差は重力と許容値を保って記録し、順次実行の回帰試験には `--base-axis-only` を使います。ノードを直接管理する試験とは別に、`ros2 launch` の SIGINT 終了と再起動を確認します。

## モデルの採用結果（#65）

| 対象 | 採用版と理由 |
| --- | --- |
| Nova5 モデル | main の `7807ef8f`。従来の feature/v4-optimization と Xacro、メッシュ、関節制限が一致し、取得する LICENSE は行末の違いだけでした。 |
| Dobot メッセージとデモ | [jazzy の先頭](https://github.com/Dobot-Arm/DOBOT_6Axis_ROS2_V4/tree/89d47c66a6e0c654dbbe6819f2291132ad0ce979) を維持。main のメッセージは同じですが、[デモ](https://github.com/Dobot-Arm/DOBOT_6Axis_ROS2_V4/blob/7807ef8fb31e8f86a76cd474a4a9cddffef6eca9/dobot_demo/dobot_demo/demo.py) は初期化を呼ばずに MovJ を送ります。仮想サービスは無効状態で起動するため、公式デモが有効化と速度設定を行う版を追跡します。 |
| FR5 | [FR5WM.urdf が削除された変更](https://github.com/FAIR-INNOVATION/frcobot_ros2/commit/3df2c4fd344223d1c03afbbdb57c04188d0433ff) の直前の `867cb32b`。従来版と FR5WM の URDF とメッシュが一致します。FR5WML は質量・慣性・形状が異なります。FR5WM の復活または別モデルへの明示的な移行まで固定します。更新時は手動調整を保護するため新しい作業先が必要です。 |
| SO-101 | main の `141aea7b`。カメラやリーダー用など5個の STL が増え、Forge の対象は18個です。使用中の follower の URDF、MJCF と参照メッシュに差分はありません。 |

### 物理挙動の比較

- MuJoCo 3.16.0 で Nova5 の `nova5.contact.xml` を読み、初期状態から第2軸だけ −8° を指令して重力ありで5,000ステップ進めると、新旧とも約 −10.27° でした。重力と到達判定は維持しました。
- SO-101 は新旧それぞれで Forge と作業空間生成を行いました。`so101.environment.xml` はバイト単位で一致しました。[把持試験](../examples/so101-grasp.md)の `--verify` は新旧とも持ち上げ量 0.0 mm、配置誤差 219.4 mm で失敗しました。通常の6関節の動作試験とは別の既知の制約です。

### MuJoCo 更新時の3機種比較（#84）

[上流 #67](https://github.com/hakoniwalab/hakoniwa-mujoco-robots/issues/67) の更新に合わせ、3.16.0（`8295c924`）と 4.2.0（[PR #139](https://github.com/teras-project/hakoniwa-robot-arm/pull/139) の `d0d3b082`）を別々の作業先で比較しました。MBody Registry は両版とも `c43a36e4` で、ゲイン、重力、関節範囲、接触除外、許容値は変えていません。物理計算とモデル生成の影響を分けるため、まず同じ MJCF を両版で読み込み、次に各版で Forge し直しました。

3.16.0 の基準値は Linux x86_64 で固定版の3機種を Forge し直して計測しました。いずれも `nq=nu=6`、重力は [0, 0, −9.81] m/s²、刻みは 0.002 s です。初期状態から10秒間、Nova5 の第2軸にだけ −8° を与え、他の入力は初期値のままにしました。

| MJCF | geom 数 | 5,000 ステップ後の第1〜6軸（度） |
| --- | ---: | --- |
| nova5.contact.xml | 14 | 0.000000, −10.267517, −0.736206, −0.505905, 0.056235, 0.000116 |
| FR5WM.contact.xml | 14 | 0.000000, 0.243334, 0.649855, −0.826684, 0.014107, −0.000741 |
| so101.xml | 30 | 0.000000, 0.030928, 0.025983, 0.006719, 0.000002, −0.000203 |

以下の引数は各機種の Forge 先に合わせます。数値は差の原因を調べるための記録です。通常の動作試験の合否条件は維持します。

```bash
python - nova5/install/nova5.contact.xml fr5/install/FR5WM.contact.xml so101/install/so101.xml <<'PY'
import json, math, sys
from pathlib import Path

import mujoco as mj

print(mj.__version__, mj.mj_versionString())
for arg in sys.argv[1:]:
    path = Path(arg)
    model = mj.MjModel.from_xml_path(str(path))
    data = mj.MjData(model)
    if path.name == "nova5.contact.xml":
        assert model.actuator(1).name == "joint2_motor"
        data.ctrl[1] = math.radians(-8)
    mj.mj_step(model, data, nstep=5000)
    print(json.dumps(dict(model=path.name, nq=model.nq, nu=model.nu,
                          ngeom=model.ngeom, dt=model.opt.timestep,
                          gravity=model.opt.gravity.tolist(),
                          degrees=[round(math.degrees(q), 6) for q in data.qpos[:6]]),
                     allow_nan=False))
PY
```

- `mj_versionString()` は Python から読み込んだライブラリの版です。各機種の単体インストールでも `standalone-versions.json` の `mujoco` と上流の `MUJOCO_VERSION.txt` を突き合わせ、Runtime のリンク先を確認します。
- 3機種のインストール、軌道追従、ROS 2、Viewer の動作を新旧で比較し、Nova5 は第2軸の指令に対する偏差も記録します。[CI の試験項目](ci.md)も参照してください。
- [SO-101 の把持](../examples/so101-grasp.md)は別に再生し、出力先を一時ファイルにして記録済みの軌道を保護します。3.16.0 では今回も持ち上げ量 0.0 mm、配置誤差 219.4 mm、傾き 0.0° で失敗しました。

#### 公式 4.2.0 での先行比較

[上流へ共有した結果](https://github.com/hakoniwalab/hakoniwa-mujoco-robots/issues/67#issuecomment-7861327052)は、Linux x86_64、Python 3.12、MBody Registry `c43a36e4` でのモデル単体試験です。Python 配布版の MuJoCo だけを切り替え、各版で Forge を実行しました。

- 同じ MJCF で上の手順を実行し、両版で表の値が小数6桁まで一致しました。各配布版のヘッダーと共有ライブラリを使った独立の C++ プログラムでも `mj_loadXML`、`mj_makeData`、`mj_step` で同じ結果を得ました。4.2.0 で再生成した MJCF でも Python の結果は同じでした。
- 各版で生成したモデルに各機種の `demo-trajectory.json` の6列を軸順に線形補間し、2 ms ごとに直接 `ctrl` に与え、最終点から1秒後まで比較しました。全ステップの関節角の差は最大約 1.03 × 10⁻¹⁵ rad、接触数はいずれも0でした。
- SO-101 は本体と作業空間の XML がそれぞれバイト単位で一致し、把持試験の結果も変わりませんでした。Nova5 はメッシュの位置に 10⁻¹⁵ m 程度の差がありました。

**FR5WM の接触判定**はデモ軌道だけでは差が見えません。3.16.0 では表示用 OBJ を接触判定でも参照しています。4.2.0 で再生成すると衝突用 STL が別に登録され、メッシュ数が7から14に増えました。次のコードで同じ1万姿勢を比較しました（NumPy 2.5.5、各版とも関節範囲は同じ）。

```python
import numpy as np
import mujoco as mj

model = mj.MjModel.from_xml_path("fr5/install/FR5WM.contact.xml")
data = mj.MjData(model)
poses = np.random.default_rng(84).uniform(*model.jnt_range.T, size=(10000, 6))
hits = set()
for i, q in enumerate(poses):
    data.qpos[:] = q
    mj.mj_forward(model, data)
    if data.ncon:
        hits.add(i)
print(model.nmesh, len(hits))
```

| Forge | 読み込み | 接触ありの姿勢数 |
| --- | --- | ---: |
| 3.16.0 | 3.16.0 | 2,038 |
| 3.16.0 | 4.2.0 | 2,038 |
| 4.2.0 | 4.2.0 | 2,045 |

旧 MJCF のままでは接触の有無が変わった姿勢は0件でした。再生成後に追加された7姿勢（0始まりで 38、598、1833、5188、6780、7967、8980）はすべて `base_link` と `upperarm_Link` の接触です。

#### 箱庭統合版 4.2.0 の検証結果

[3機種の比較を完了し、#84 をクローズしました](https://github.com/teras-project/hakoniwa-robot-arm/issues/84#issuecomment-8053184816)。[上流への報告](https://github.com/hakoniwalab/hakoniwa-mujoco-robots/issues/67#issuecomment-8053190128)にも結果をまとめています。

- **起動と操作**　Ubuntu 24.04 x86_64 で Nova5、FR5、SO-101 を構築し、Runtime が読み込んだ共有ライブラリと Python の MuJoCo が各版で一致することを確認しました。両版とも標準デモが動き、Viewer（Xvfb、Mesa）で一時停止・再開、リセット、終了を確認しました。
- **ROS 2**　Humble、Jazzy ともに [3.16.0 の参考結果（同じベースの #138）](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/51601170036) と [4.2.0 の CI](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/51603723807) で3機種の動作・停止試験が通りました。
- **動作と既知の制約**　再生成した3機種のモデルでも、5,000 ステップ後の全関節角は上の表と小数6桁まで一致しました。Nova5 の第2軸は両版とも −8° の指令に対して −10.267517° でした。SO-101 の任意試験である把持の `--verify`は両版とも持ち上げ量 0.0 mm、配置誤差 219.4 mm で失敗しました。
- **FR5 の接触判定**　台座と上腕の衝突形状だけを専用 STL から従来の OBJ に戻すと、上記の7姿勢はすべて非接触になりました。専用 STL での最大侵入量は約 0.062 mm です。干渉判定に依存する軌道は[移行手順](../installation/standalone.md)に沿って更新後に再確認してください。
