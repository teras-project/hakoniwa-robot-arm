# 利用ガイド

初めてなら [クイックスタート](../README.ja.md#クイックスタート)で Nova5 のデモを見てみましょう。通常の導入では Robot Arm を clone すると、あとはインストーラが Business Pack とモデルを取得します。

## インストールと操作

[機種別の対応表](reference/robots.md)で環境と機能を確認し、[インストーラの使い方](installation/README.md)でオプションを選びます。以下は Nova5・FR5・SO-101 の手順です。

| 環境 | インストール | 構築後にできること |
| --- | --- | --- |
| Ubuntu 24.04・macOS（Apple Silicon） | [ホストの準備と構築](installation/standalone.md) | [Viewer でデモを再生する](operation/standalone.md) |
| Windows x64 | [PowerShell で構築](installation/windows.md) | [run.ps1 で操作する](operation/standalone.md#windows-native-で操作する) |
| Ubuntu 24.04・ROS 2 Jazzy | [仮想アームと Bridge の構築](installation/ros2.md) | [関節状態を読み、指令を送る](operation/ros2.md) |
| Ubuntu 22.04・ROS 2 Humble | [仮想アームと Bridge の構築](installation/ros2.md#ubuntu-2204humble) | [関節状態を読み、指令を送る](operation/ros2.md) |
| Linux・Docker Engine | [イメージ作成と構築](installation/docker.md) | コンテナ内で動作を自動確認する |

Excavator は [Ubuntu・macOS で走行とアーム動作を試す手順](installation/standalone.md#mathscavator9000-の移動モデル)、KUKA iiwa 14 は [Recipe による手動構築](advanced/iiwa14.md)へ進んでください。

すでにインストール済みなら [起動・状態確認・停止](operation/README.md)へ進みます。[動かないとき](operation/troubleshooting.md)は、作業先やログを確認してください。

## 次に試すこと

- [実例](examples/README.md)で ゲームパッド操作や SO-101 の把持、独自の ROS 2 ノードを試す
- [応用構成](advanced/README.md)で実機接続、Host + Docker、Excavator の手順と検証状況を確認する
- [参照資料](reference/README.md)で機種ごとの関節名、モデル変換、Dobot サービスを調べる

## 開発と配布

- [開発ガイド](development/README.md)から手動構築、依存の更新、[GitHub Actions の検証範囲と失敗時の対応](development/ci.md)を調べる
- [設計文書](design/README.md)でシミュレータの構成やデータの流れを理解する
- [ライセンス情報](license/README.md)でモデルの出典と再配布の条件を確認する
