# 利用ガイド

初めて使う場合は [Quick Start](../README.ja.md#クイックスタート) で Nova5 を動かすか、[環境別のインストーラ](procedures/README.md)で利用する OS と機種を選びます。Nova5・FR5・SO-101 の通常の導入は Robot Arm を clone するところから始めます。Business Pack と必要な依存はインストーラが取得します。

## 目的から選ぶ

| 目的 | ガイド |
| --- | --- |
| Ubuntu・macOS で MuJoCo Viewer を開く | [ホストの準備と構築](procedures/host-standalone/installer.md) → [デモの起動と停止](procedures/run.md) |
| Windows で PowerShell を使う | [開発環境と構築](procedures/windows-host-standalone/installer.md) → [run.ps1 で操作](procedures/run.md#windows-native-で操作する) |
| Ubuntu で ROS 2 Jazzy から指令を送る | [Jazzy の導入・仮想アームの操作](procedures/host-ros2/installer.md) |
| Linux の Docker 内で動作を検証する | [Docker-only の構築・試験](procedures/docker-only/installer.md) |
| インストール済みの機種をもう一度動かす | [起動・状態確認・停止とトラブルシューティング](procedures/run.md) |
| 自動試験の結果を調べる | [GitHub Actions の実行範囲と失敗時の対応](ci.md) |

[対応ロボット](reference/robots.md)に機種の識別子、モデル、関節名をまとめています。README の SO-101 把持デモと Excavator の掘削は専用の構成を使います。

## 応用と開発

- [専用デモ・手動構築・実機接続](procedures/manual.md)に、インストーラとは別に用意する環境と検証状況をまとめています。
- [設計文書](design/README.md)では、シミュレータの構成、設定の反映、端末ごとの役割を説明します。
- [参照資料](reference/README.md)では、機種別仕様と Model Forge によるモデル変換を扱います。
- [ライセンス情報](license/README.md)には、依存コンポーネント、モデル出典と再配布条件を記録しています。
