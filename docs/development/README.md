# 開発ガイド

- [設定の変更と反映](../design/configuration-workflow.md)で、モデル変換、configure、再ビルドが必要になる条件を調べる
- [依存バージョンの確認と更新](dependencies.md)で、共通部分と機種ごとの固定値を確認する
- [軽量テストと GitHub Actions](ci.md)で、ローカルの試験と CI の失敗時の調べ方を確認する

## 手動構築

[機種別の対応状況](../reference/robots.md)を確認し、利用する構成に対応した[インストーラ](../installation/README.md)を選びます。工程ごとに確認する場合は、[作業先と端末の使い分け](manual-build.md)を読み、以下から構成を1つ選んでください。環境別のページに準備から停止までの手順があります。

| Nova5 の構成 | シミュレータ | ROS 2 |
| --- | --- | --- |
| [Ubuntu・macOS](standalone.md) | ホスト | なし |
| [Windows native](windows.md) | ホスト | なし |
| [Ubuntu・ROS 2 Jazzy](ros2.md) | ホスト | 同じホスト |
| [Docker-only の対話操作](docker.md) | コンテナ | 同じコンテナ |
| [Host + Docker](../advanced/README.md) | ホスト | コンテナ |

[Dobot 仮想サービスの構築](dobot-build.md) · [共通アプリの非同期 RPC](rpc-services.md) · [センサ実装の選択](sensors.md) · [専用デモ](../examples/README.md) · [実機接続](../advanced/real-robot.md)
