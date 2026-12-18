# 利用ガイド

初めてなら [クイックスタート](../README.ja.md#クイックスタート)で Nova5 のデモを見てみましょう。通常の導入では Robot Arm を clone すると、あとはインストーラが Business Pack とモデルを取得します。

## インストールと操作

[インストーラの使い方](installation/README.md)で機種とオプションを選びます。Nova5、FR5、SO-101 は次の4構成で利用できます。

| 環境 | インストール | 構築後にできること |
| --- | --- | --- |
| Ubuntu 24.04・macOS（Apple Silicon） | [ホストの準備と構築](installation/standalone.md) | [Viewer でデモを再生する](operation/standalone.md) |
| Windows x64 | [PowerShell で構築](installation/windows.md) | [run.ps1 で操作する](operation/standalone.md#windows-native-で操作する) |
| Ubuntu 24.04・ROS 2 Jazzy | [仮想アームと Bridge の構築](installation/ros2.md) | [関節状態を読み、指令を送る](operation/ros2.md) |
| Ubuntu 22.04・ROS 2 Humble | [仮想アームと Bridge の構築](installation/ros2.md#ubuntu-2204humble) | [関節状態を読み、指令を送る](operation/ros2.md) |
| Linux・Docker Engine | [イメージ作成と構築](installation/docker.md) | コンテナ内で動作を自動確認する |

すでにインストール済みなら [起動・状態確認・停止](operation/README.md)へ進みます。[動かないとき](operation/troubleshooting.md)は、作業先やログを確認してください。

## 次に試すこと

- [実例](examples/README.md)で Nova5 のゲームパッド操作や SO-101 の把持、独自の ROS 2 ノードを試す
- [応用構成](advanced/README.md)で実機接続、Host + Docker、Excavator の手順と検証状況を確認する
- [参照資料](reference/README.md)で機種ごとの関節名、モデル変換、Dobot サービスを調べる

## 開発と配布

- [開発ガイド](development/README.md)から手動構築、依存の更新、[GitHub Actions の検証範囲と失敗時の対応](development/ci.md)を調べる
- [設計文書](design/README.md)でシミュレータの構成やデータの流れを理解する
- [ライセンス情報](license/README.md)でモデルの出典と再配布の条件を確認する
