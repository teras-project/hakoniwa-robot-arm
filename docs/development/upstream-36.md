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
3. Nova5 のモデルと ROS メッセージは別の入力です。FR5 は手動調整を保護するため新しい生成先を使います。MuJoCo Robots が指定する 3.16.0 と Nova5・FR5 の Forge 用 Python パッケージの一致も確認します。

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
