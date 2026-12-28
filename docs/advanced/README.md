# 応用構成

## Host + Docker

ホストでシミュレータを動かし、Linux コンテナ内の ROS 2 Jazzy と接続します。Nova5・FR5・SO-101 は専用のコマンドで自動構築できます。すべてをコンテナ内で動かす場合は [Linux の Docker-only 手順](../installation/docker.md)を使います。

| ホスト | 自動構築と動作試験（実験版） | Nova5 の手動構築 |
| --- | --- | --- |
| macOS・Linux | [`tools/desktop.py`](host-docker/macos-linux.md#自動構築と仮想アームの試験実験版) | [ホストとコンテナの接続](host-docker/macos-linux.md#準備) |
| Windows | [`desktop.ps1`](host-docker/windows.md#powershell-での自動構築実験版) | [PowerShell と Docker Desktop](host-docker/windows.md#準備) |

CI では [Ubuntu ホストとコンテナの接続](../../.github/workflows/docker-only.yml)、[Windows 内の Nova5 の仮想 RPC](../../.github/workflows/windows-arm.yml) を試験します。macOS・Windows ホストと Docker Desktop 間の通信、Viewer 表示は未検証です。

## 機種別の手順

- [Excavator の走行と掘削](excavator/README.md) — [Ubuntu・macOS の移動モデル](../installation/standalone.md#mathscavator9000-の移動モデル)は `install.sh` で構築できます。実験的な掘削と Windows native は手動です。
- [KUKA iiwa 14 と手首の力覚センサー](iiwa14.md) — 箱庭単体のインストーラと手動の Recipe の両方を使えます。

## Nova5 の実機接続

Ubuntu で [Nova5 を手動構築](../development/ros2.md#準備)し、仮想環境で動作を確認してから、[実機ドライバの追加](real-robot.md)に進みます。実機接続はインストーラの対象外です。**公式デモを実機や `both` に送らないでください。**

[専用デモと独自ノード](../examples/README.md) · [利用ガイド](../README.md)
