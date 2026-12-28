# 実例

通常の [Viewer デモ](../operation/standalone.md)では、選んだ機種の関節があらかじめ決められた軌道で動きます。DualSense はインストーラで準備できます。SO-101 の把持と独自の ROS 2 ノードの例は、別の作業先で行う[手動構築](../development/README.md)を前提にしています。

| 試すこと | 必要な環境 |
| --- | --- |
| [Nova5・FR5・SO-101 を DualSense で操作する](gamepad.md) | Ubuntu 24.04 native・macOS（Apple Silicon）。[疑似入力試験](../installation/standalone.md#dualsense-で手動操作する)にはパッド不要 |
| [SO-101 でキューブをつかんで置く](so101-grasp.md) | 箱庭単体。キューブと爪の設定、把持用の軌道を使う |
| [独自の ROS 2 ノードから Nova5 を操作する](custom-ros2-nodes.md) | Dobot の仮想サービスと ROS 2 の開発環境 |

[ショベルカーの実験的な掘削](../advanced/excavator/README.md)は専用の Recipe を使います。
