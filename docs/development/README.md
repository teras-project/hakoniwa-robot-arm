# 開発ガイド

- [設定の変更と反映](../design/configuration-workflow.md)で、モデル変換、configure、再ビルドが必要になる条件を調べる
- [依存バージョンの確認と更新](dependencies.md)で、共通部分と機種ごとの固定値を確認する
- [軽量テストと GitHub Actions](ci.md)で、ローカルの試験と CI の失敗時の調べ方を確認する

通常の導入には [インストーラ](../installation/README.md)を使います。工程ごとに調べるときは、[手動構築の準備](setup.md)を読み、[端末の使い分け](conventions.md)を確認してください。

## 工程ごとに開発・調査する

以下は Nova5 を例に、個別のビルド手順を確認したい開発者向けの資料です。各ページのパスや端末はその行の手動セットアップを前提としています。

| 構成 | 準備 | ビルド | 操作 |
| --- | --- | --- | --- |
| Ubuntu・macOS | [setup](host-standalone/setup.md) | [build](host-standalone/build.md) | [operation](host-standalone/operation.md) |
| Windows native | [setup](windows-host-standalone/setup.md) | [build](windows-host-standalone/build.md) | [operation](windows-host-standalone/operation.md) |
| Ubuntu Host ROS 2 | [setup](host-ros2/setup.md) | [build](host-ros2/build.md) | [operation](host-ros2/operation.md) |
| Docker-only の対話操作 | [setup](docker-only/setup.md) | [build](docker-only/build.md) | [operation](docker-only/operation.md) |

[Dobot 仮想サービスの構築](dobot-build.md) · [センサ実装の選択](build.md#センサの実装を選ぶ準備) · [専用デモ](../examples/README.md) · [Host + Docker と実機接続](../advanced/README.md)
