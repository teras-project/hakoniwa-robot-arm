# 対応ロボット

## 対応状況

### 対応プラットフォーム

各行のリンクから構築手順を開けます。この表は**自動構築**の対応範囲を示します。試験した環境は [CI の検証範囲](../development/ci.md)と各手順の確認状況を参照してください。

| 利用構成 | Nova5 | FR5 | SO-101 | Excavator | iiwa 14 |
| --- | :---: | :---: | :---: | :---: | :---: |
| [Ubuntu 24.04 単体](../installation/standalone.md#ubuntu-2404) | ✅ | ✅ | ✅ | ✅ | — |
| [macOS 単体（Apple Silicon）](../installation/standalone.md#macosapple-silicon) | ✅ | ✅ | ✅ | ✅ | — |
| [Windows 11 x64 単体](../installation/windows.md) | ✅ | ✅ | ✅ | — | — |
| [Ubuntu 22.04・ROS 2 Humble](../installation/ros2.md#ubuntu-2204humble) | ✅ | ✅ | ✅ | — | — |
| [Ubuntu 24.04・ROS 2 Jazzy](../installation/ros2.md#ubuntu-2404jazzy) | ✅ | ✅ | ✅ | — | — |
| [Docker-only（Linux）](../installation/docker.md) | ✅ | ✅ | ✅ | — | — |
| Host + Docker（[macOS・Linux](../advanced/host-docker/macos-linux.md#自動構築と仮想アームの試験実験版)／[Windows](../advanced/host-docker/windows.md#powershell-での自動構築実験版)） | 🧪 | 🧪 | 🧪 | — | — |

✅ 対応　🧪 実験的な対応　— 対象外

### 共通機能

| 機能 | Nova5 | FR5 | SO-101 | Excavator | iiwa 14 |
| --- | :---: | :---: | :---: | :---: | :---: |
| [箱庭単体の自動デモ](../operation/standalone.md) | ✅ | ✅ | ✅ | [✅](../installation/standalone.md#mathscavator9000-の移動モデル) | [手動構築](../advanced/iiwa14.md#アームを動かす) |
| [OSS センサー](../development/sensors.md) | — | — | 力覚・LiDAR | — | [力覚（手動構築）](../advanced/iiwa14.md#力覚センサーを使う) |
| [ゲームパッド操作](../installation/standalone.md#dualsense-で手動操作する) | ✅ | ✅ | ✅ | [手動構築](../../recipes/excavator/config/environment/README.md#再生成と実行) | — |
| [デジタルツイン動作](dobot-services.md) | ✅ | — | — | — | — |

ゲームパッドの自動構築は Ubuntu 24.04 native・macOS（Apple Silicon）向けです。Excavator の操作には専用の macOS 用設定を使います。

ここでいう**デジタルツイン動作**は、メーカーが提供する実機用の制御 API を仮想ロボットでも使い、上位アプリケーションから接続先を切り替えられる機能です。現在は Nova5 の Dobot 公式 ROS 2 サービスの一部に対応します。仮想環境と実機の軌道や安全性の一致は保証しません。[実機接続](../advanced/real-robot.md)には Ubuntu での追加手順が必要です。

## 機種別の特徴

[インストーラ](../installation/README.md)を使った場合は[起動・停止と試験](../operation/README.md)にも同じ `--robot` を指定します。

| 機種 | `--robot` | 基本モデル | 特徴と操作例 |
| --- | --- | --- | --- |
| DOBOT Nova5 | `nova5` | `nova5.contact.xml` | 6軸。[Dobot 仮想サービス](dobot-services.md)と `/joint_states_robot` |
| FAIRINO FR5 | `fr5` | `FR5WM.contact.xml` | 6軸。[URDF の不整合](../../sources/models/fr5/README.md)を初回に作業コピーで補正 |
| SO-101 follower | `so101` | `so101.xml` | アーム5軸とグリッパー。[キューブ把持](../examples/so101-grasp.md)は専用の軌道を使用 |
| MathScavator9000 Excavator | `excavator` | `excavator.mobile.xml` | 6輪の走行台車と4関節。[走行と実験的な掘削](../advanced/excavator/README.md)・[Windows 手動構築](../advanced/excavator/windows.md) |
| KUKA LBR iiwa 14 | 対象外 | `iiwa14.xml` | 7軸と[手首の力覚センサー](../advanced/iiwa14.md#力覚センサーを使う)。Recipe で手動構築 |

FR5 と SO-101 の [ROS 2 操作](../operation/ros2.md#仮想アームに指令を送る)には `/joint_trajectory` と `/joint_states` を使います。

## ロボット名を置き換えるポイント

以下は[開発用の手動構築](../development/README.md)で使うファイル名の読み替えです。Recipe の `<robot>` には、`nova5`、`fr5`、`so101`、`iiwa14`、`excavator` を指定できます。

| Nova5手順中の項目 | 共通表現 |
| --- | --- |
| `recipes/nova5/nova5-model-forge.yaml` | `recipes/<robot>/<robot>-model-forge.yaml` |
| `recipes/nova5/nova5-joint-trajectory-control.yaml` | `recipes/<robot>/<robot>-joint-trajectory-control.yaml` |
| `tools/recipe/nova5.py` | `tools/recipe/<robot>.py` |
| `model-forge/nova5/` | `model-forge/<robot>/` |
| `recipes/nova5-joint-trajectory-control/` | `recipes/<robot>-joint-trajectory-control/` |

たとえば、対象を一度だけ選んで次のように参照できます。`ROBOT`には`nova5`、`fr5`、`so101`、`iiwa14`、`excavator`のいずれかを指定します。以下は`fr5`の例です。

```bash
export ROBOT=fr5

python tools/recipe.py configure \
  --recipe "$ARM_PACK/recipes/$ROBOT/$ROBOT-model-forge.yaml"
python "$ARM_PACK/tools/recipe/$ROBOT.py" forge

python tools/recipe.py configure \
  --recipe "$ARM_PACK/recipes/$ROBOT/$ROBOT-joint-trajectory-control.yaml"
python "$ARM_PACK/tools/recipe/$ROBOT.py" configure --headless
python "$ARM_PACK/tools/recipe/$ROBOT.py" build --headless
python "$ARM_PACK/tools/recipe/$ROBOT.py" doctor
```

オプションは機種ごとの Recipe の `--help` で確認してください。
生成されるファイルは、ロボット名ごとに `HAKONIWA_WORK_DIR`配下のディレクトリ内に作成されます。

## Robot Model の関節名

関節名は各モデルの軌道JSONや JointState に使用します。ROS 2 の
`hakoniwa_arm_samples control` は Dobot 公式サービスによる **Nova5 専用**の
小動作サンプルで、他のロボットの関節名を `--joint-names` で指定する機能はありません。

| Robot | 関節名（軌道順） |
| --- | --- |
| Nova5 | `joint1 joint2 joint3 joint4 joint5 joint6` |
| FR5 | `j1_joint j2_joint j3_joint j4_joint j5_joint j6_joint` |
| SO-101 | `shoulder_pan shoulder_lift elbow_flex wrist_flex wrist_roll gripper` |
| iiwa 14 | `joint1 joint2 joint3 joint4 joint5 joint6 joint7` |
| MathScavator9000 | `base_chassis_joint chassis_boom_joint boom_stick_joint stick_bucket_joint` |

## MathScavator9000固有情報

公開MathScavator9000 URDFを固定revisionから取得し、mesh正規化、4軸position actuator、6輪差動base、隣接contact除外を加えて`excavator.mobile.xml`を生成します。bucket proxy、HField、50個の剛体球によるsoilを含む`excavator.soil.xml`は掘削操作用の実験的PoCで、土質力学モデルではありません。

## アームの ROS 2 接続

インストーラで構築した場合は、[仮想アームの操作例](../operation/ros2.md#仮想アームに指令を送る)を使います。Nova5 の対応 API は[公式サービスの手順](dobot-services.md)を参照してください。

ROS 2 TCP設定の生成先も、次のようにロボット名で切り替わります。

```text
$HAKONIWA_WORK_DIR/recipes/<robot>-joint-trajectory-control/config/ros2-tcp
```

手動の Host + Docker 構成で接続する場合は、このロボット固有ディレクトリを`HAKONIWA_ROS2_TCP_CONFIG`へ指定します。異なるロボットの設定を混在させないでください。

## 機種固有情報とライセンス

機種固有のモデル取得元、固定revision、変換内容は`recipes/<robot>/`と`sources/models/<robot>/`で管理します。Robot Model本体はGit管理せず、Forgeによってworkへ取得・生成します。

ライセンスと再配布条件は[Robot Modelのライセンス情報](../license/robot-models.md)を参照してください。特にFR5は上流ライセンスが未確定のため、モデルや正規化済みURDFを外部へ再配布しません。Forgeは[FR5 source normalization](../../sources/models/fr5/README.md)に従い、利用者のwork内で正規化します。
