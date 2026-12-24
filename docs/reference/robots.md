# 対応ロボット

## 対応状況

[インストーラ](../installation/README.md)と [run コマンド](../operation/README.md)では次の3機種を選択できます。Ubuntu・macOS・Windows の箱庭単体、Ubuntu の ROS 2 Jazzy、Linux の Docker-only で画面なしの試験を行います。Docker-only は専用の `docker/arm.bash` を使います。[CI の検証範囲](../development/ci.md)も参照してください。

| 機種 | `--robot` | モデル | ROS 2 の指令と関節状態 |
| --- | --- | --- | --- |
| DOBOT Nova5 | `nova5` | `nova5.contact.xml` | Dobot 仮想サービス・`/joint_states_robot` |
| FAIRINO FR5 | `fr5` | `FR5WM.contact.xml` | `/joint_trajectory`・`/joint_states` |
| SO-101 follower | `so101` | `so101.xml` | `/joint_trajectory`・`/joint_states`（アーム5軸とグリッパー） |

FR5 は [URDF の既知の不整合](../../sources/models/fr5/README.md)を初回に作業コピーで補正します。SO-101 の[キューブ把持](../examples/so101-grasp.md)は専用のデモです。

走行台車と4関節のアームを持つ MathScavator9000 Excavator は [専用 Recipe](../../recipes/excavator/README.md) を使います。`--robot excavator` は未対応です。

KUKA LBR iiwa 14（7軸、手首に力覚センサー）は[専用の手順](../advanced/iiwa14.md)で手動構築します。`--robot iiwa14` は未対応です。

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
