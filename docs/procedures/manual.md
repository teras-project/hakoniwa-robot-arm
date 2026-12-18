# 専用デモと手動構築

通常の導入は [インストーラ](README.md)、構築後の起動・停止は [run コマンド](run.md)を使います。このページはゲームパッド、把持デモ、独自の設定、インストーラ対象外の構成を扱います。

## 既存の環境と混ぜずに準備する

手動構築では [セットアップの共通手順](setup.md#cloneと依存リポジトリ)で Robot Arm と Business Pack を同じ親の下に用意します。インストーラで取得した依存や作業先を書き換えないように、別の空の親ディレクトリを使ってください。各環境の `setup` → `build` → `operation` の順で進めます。

既定の `work-host` や `work-docker-jazzy` は手動構築で使うパスです。インストーラの出力を移動したり、別の構成の profile を読み込んだりしないでください。[端末の使い分け](conventions.md)と[設定の反映方法](../design/configuration-workflow.md)も参照してください。

## デモを選ぶ

- [SO-101 のキューブ把持](so101-grasp-demo.md)では専用の作業空間と軌道を生成します。通常のデモは関節の動作を確認します。
- [Nova5 の PS5 ゲームパッド操作](host-standalone/setup-gamepad.md)では [専用 Launcher を生成](host-standalone/build-gamepad.md)して[手動で操作](host-standalone/operation-gamepad.md)します。

## インストーラの対象外

| 構成 | 手動手順・状況 | 今後の対応 |
| --- | --- | --- |
| macOS Host + Docker | [setup](host-docker/setup.md) → [build](host-docker/build.md) → [operation](host-docker/operation.md) | [#44](https://github.com/teras-project/hakoniwa-robot-arm/issues/44) |
| Windows Host + Docker | [setup](windows-host-docker/setup.md) → [build](windows-host-docker/build.md) → [operation](windows-host-docker/operation.md)。Dobot 専用 Asset と RPC の結合は未検証 | [#45](https://github.com/teras-project/hakoniwa-robot-arm/issues/45) |
| ROS 2 Humble | Dobot 経路は [Python 3.10 との互換性確認](https://github.com/teras-project/hakoniwa-robot-arm/issues/14)が必要 | [#46](https://github.com/teras-project/hakoniwa-robot-arm/issues/46) |
| Excavator | [専用 Recipe](../../recipes/excavator/README.md)から [macOS・Ubuntu・WSL2](excavator/host-standalone/setup.md) または [Windows native](excavator/windows-host-standalone/setup.md) を選択。掘削は実験的 | [#47](https://github.com/teras-project/hakoniwa-robot-arm/issues/47) |

## 工程ごとに開発・調査する

以下は Nova5 を例に、個別のビルド手順を確認したい開発者向けの資料です。各ページのパスや端末はその行の手動セットアップを前提としています。

| 構成 | 準備 | ビルド | 操作 |
| --- | --- | --- | --- |
| Ubuntu・macOS | [setup](host-standalone/setup.md) | [build](host-standalone/build.md) | [operation](host-standalone/operation.md) |
| Windows native | [setup](windows-host-standalone/setup.md) | [build](windows-host-standalone/build.md) | [operation](windows-host-standalone/operation.md) |
| Ubuntu Host ROS 2 | [setup](host-ros2/setup.md) | [build](host-ros2/build.md) | [operation](host-ros2/operation.md) |
| Docker-only の対話操作 | [setup](docker-only/setup.md) | [build](docker-only/build.md) | [operation](docker-only/operation.md) |

## Nova5 の ROS 2 応用

- [Dobot 仮想サービスの構築](ros2/dobot-build.md)、[サービスによる操作](ros2/arm-operations.md)、[独自ノードの作成](ros2/custom-nodes.md)は手動構築用のパスを使います。
- [実機ドライバの追加と real／both](host-ros2/real.md)は Ubuntu で手動構築し、箱庭での確認を終えた人向けです。実機接続はインストーラの対象外です。公式デモを実機や `both` に送らないでください。
