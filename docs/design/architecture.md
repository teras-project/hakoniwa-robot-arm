# シミュレータの構成と仕組み

[English](architecture.en.md) · [利用ガイド](../README.md)

## Nova5 の ROS 2 接続

以下は Nova5 の仮想 Dobot サービスを使う構成です。FR5 と SO-101 は関節軌道と状態の topic を使い、Dobot サービスと PDU-RPC は使いません。

シミュレータ側と ROS 2 側を TCP で分離します。Dobot 公式 ROS サービスは Service Bridge → PDU-RPC → Dobot Native Asset に接続し、関節状態は既存 TCP/PDU Bridge から `/joint_states_robot` へ remap します。ROS のサービス／topic は ROS 2 側で終端します。

```mermaid
flowchart LR
  subgraph SIM["シミュレータ側<br/>Host / Docker"]
    SimApp["Dobot Native Asset<br/>MuJoCo + 箱庭ロボットランタイム"]
    Core["箱庭コア機能<br/>(SHM)"]
    PduBridge["箱庭PDU<br/>TCP Bridge (状態)"]
    Rpc["PDU-RPC server<br/>TCP 54020"]
    SimApp -->|"JointState PDU"| Core
    Core --> PduBridge
    Rpc -->|"Dobot request"| SimApp
  end

  subgraph ROS["ROS 2側（Jazzy）<br/>Ubuntu / Docker"]
    RosBridge["箱庭 ROS topic Bridge"]
    Service["Dobot Service Bridge"]
    ControlNode["制御ノード"]
    MonitorNode["監視ノード"]
    ControlNode -->|"/dobot_bringup_ros2/srv/*<br/>dobot_msgs_v4/srv/*"| Service
    RosBridge -->|"/joint_states_robot<br/>sensor_msgs/msg/JointState"| MonitorNode
  end

  PduBridge -->|"TCP（既定ポート: 54001）"| RosBridge
  Service -->|"TCP（既定ポート: 54020）"| Rpc
```

### シミュレータの構成

シミュレータ側では、MuJoCo と箱庭ロボットランタイムが物理シミュレーション、Dobot サービスの受付、関節状態の出力を行います。PDU-RPC はサービス要求を Native Asset に送り、箱庭 PDU TCP Bridge は SHM 上の関節状態を ROS 2 側へ中継します。Viewer と headless を選択できます。

### ROS 2側の構成

`dobot.launch.py` は既定で箱庭の Service Bridge と topic Bridge を同時に起動します。制御には `dobot_msgs_v4/srv/GetAngle`、`MovJ`、`ServoJ` など、観測には `sensor_msgs/msg/JointState` を使用します。仮想 `MovL` の joint mode は関節空間の近似で Cartesian 直線ではなく、仮想 `DO` は 1～24 の状態／パルスのみで物理グリッパーはありません。[対応 API と安全上の注意](../procedures/ros2/arm-operations.md)を参照してください。

### 箱庭ロボットランタイム

箱庭ロボットランタイムは、ロボットごとの挙動や通信構成を定義ファイルから組み立てる共通基盤です。主に以下を入力として、物理モデル、制御入力、状態出力、通信経路を構成します。

- 箱庭アセットマニフェスト
- MuJoCoモデル（MJCF）
- PDU定義とPDU通信定義
- アクチュエータ、コントローラ、センサ設定

本リポジトリは各対応ロボット用の設定値と設定ファイルの組み合わせを所有し、各項目の意味、参照関係、検証規則は`hakoniwa-robot-runtime`を正本とします。通常利用ではこれらの設定を変更する必要はありませんが、ロボット構成や制御方法を変更する場合は、次の文書を参照してください。

- [Robot Runtime Configuration](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/main/docs/configuration.md): Asset Manifest、Runtime、actuator、controller、state-output、PDU、Endpointの設定仕様と参照関係
- [Robot Runtime Design](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/main/docs/design.md): Runtimeの責務、内部構成、Adapterとの境界
- [Runtime-owned JSON Schemas](https://github.com/hakoniwalab/hakoniwa-robot-runtime/tree/main/schemas): Runtimeが所有する機械可読な設定Schema
- [Hakoniwa PDU Endpoint Schemas](https://github.com/hakoniwalab/hakoniwa-pdu-endpoint/tree/main/config/schema): PDU Definition、PDU Types、Endpoint、Cache、Comm形式の正本

具体的な設定例として、Nova5では次のファイルを使用します。FR5／SO-101／MathScavator9000にも`recipes/<robot>/`以下に機種固有の設定があります。

| 設定 | Nova5の設定ファイル | 主な役割 |
| --- | --- | --- |
| Asset Manifest | [`recipes/nova5/asset-manifest.json`](../../recipes/nova5/asset-manifest.json) | モデル、PDU、Endpoint、Runtime componentを束ねる入口 |
| Runtime | [`recipes/nova5/config/runtime.json`](../../recipes/nova5/config/runtime.json) | actuator Runtimeの共通設定とcommand timeout |
| MuJoCo actuator | [`recipes/nova5/actuator.yaml`](../../recipes/nova5/actuator.yaml) | position actuatorの`kp`、`dampratio`、`ctrlrange`。ゲイン変更は再Forgeが必須。調整手順は[Model Forge](../reference/model-forge.md#4-kpとdampratioの調整)を参照 |
| Actuator / Controller / State Output | [`recipes/nova5/config/`](../../recipes/nova5/config) | joint binding、軌道制御、関節状態出力 |
| PDU Definition / Types | [`recipes/nova5/config/pdu/`](../../recipes/nova5/config/pdu) | Nova5が使用するPDU robot、channel、message type |
| Endpoint | [`recipes/nova5/config/endpoint/nova5_endpoint.json`](../../recipes/nova5/config/endpoint/nova5_endpoint.json) | PDU Definitionと通信backendの選択 |

`nova5.py configure`がwork側へ生成する`launcher.json`や、Forgeが生成するMJCFは手作業で編集しません。Dobot構成は[専用の変換ツール](../procedures/ros2/dobot-build.md)を使ってLauncherを切り替え、再configure後は再適用します。変更対象ごとのForge／configure／buildの区別、生成先、反映確認は[設定変更と反映方法](configuration-workflow.md)を参照してください。

## 箱庭Business Packとの関係

[hakoniwa-business-pack](https://github.com/hakoniwalab/hakoniwa-business-pack)は、箱庭シミュレーションに必要な依存関係、共通実行環境、ビルド手順を管理するComposerです。本リポジトリはロボット固有のモデル、設定、アプリケーションを提供し、環境の構築と分離にはBusiness PackのWorkspace、Foundation、Recipeの仕組みを利用します。

```mermaid
flowchart LR
  Recipe["Recipe<br/>必要条件と構築手順"] --> Composer["Business Pack<br/>Composer"]
  Composer --> Sources["依存リポジトリ<br/>clone / revision解決"]
  Composer --> Foundation["Foundation<br/>共通実行環境"]
  Composer --> Work["Workspace<br/>生成物の分離"]
  Foundation --> Arm["Nova5<br/>configure / build / start"]
  Work --> Arm
```

### Workspace

Workspaceは、使用するFoundationと生成物を他の作業環境から分離するための実行環境です。`workspace.py enter --workdir <path>`で専用シェルへ入り、選択したパスが`HAKONIWA_WORK_DIR`に設定されます。子シェルの開始ディレクトリは`hakoniwa-business-pack`のリポジトリルート（`tools/`ディレクトリがある場所）です。Foundation、Forge、Recipeのビルド、設定、ログ、セッションは、作業ディレクトリではなく選択したworkディレクトリ以下へ生成されます。

### Foundation

Foundationは、複数のシミュレーションで再利用する箱庭の共通実行環境です。Nova5では、箱庭コア、PDU Endpoint、PDU Bridge、Python API、Launcher、および実行時設定を`HAKONIWA_WORK_DIR/foundation/`以下へ構築します。

### Recipe

Recipeは、「何が必要で、どのrevisionを使い、何を構築・検証するか」を記述したYAMLファイルです。Business Packの`tools/recipe.py`はRecipeを読み、次の処理を行います。

- `plan`: clone、checkout、再利用、Foundationビルドの予定を表示
- `configure`: 依存リポジトリを準備し、必要なFoundationとPython依存を構築
- `doctor`: FoundationとRecipe依存が実行可能な状態か検査

本リポジトリの`tools/recipe/<robot>.py`は、その環境を利用して各ロボット固有のForge、configure、build、start、stopを実行します。対応するentrypointと置換方法は[対応ロボット](../reference/robots.md)を参照してください。
