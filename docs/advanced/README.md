# 応用構成

Host + Docker ではホストでシミュレータを動かし、コンテナ内の ROS 2 と接続します。すべてをコンテナ内で動かす場合は [Linux の Docker-only インストーラ](../installation/docker.md)を使えます。

## インストーラの対象外

| 構成 | 手動手順・状況 | 今後の対応 |
| --- | --- | --- |
| macOS Host + Docker | [ホストとコンテナの接続](host-docker/macos-linux.md)。Linux ホストの設定も併記 | [#44](https://github.com/teras-project/hakoniwa-robot-arm/issues/44) |
| Windows Host + Docker | [PowerShell と Docker Desktop の手順](host-docker/windows.md)。Dobot 専用 Asset と RPC の結合は未検証 | [#45](https://github.com/teras-project/hakoniwa-robot-arm/issues/45) |
| ROS 2 Humble | Dobot 経路は [Python 3.10 との互換性確認](https://github.com/teras-project/hakoniwa-robot-arm/issues/14)が必要 | [#46](https://github.com/teras-project/hakoniwa-robot-arm/issues/46) |
| Excavator | [走行試験と実験的な掘削](excavator/README.md) | [#47](https://github.com/teras-project/hakoniwa-robot-arm/issues/47) |

## Nova5 の実機接続

Ubuntu で [Nova5 を手動構築](../development/ros2.md#準備)し、仮想環境で動作を確認してから、[実機ドライバの追加](real-robot.md)に進みます。実機接続はインストーラの対象外です。**公式デモを実機や `both` に送らないでください。**

[専用デモと独自ノード](../examples/README.md) · [利用ガイド](../README.md)
