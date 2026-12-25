# Linux の Docker で3機種の ROS 2 Jazzy 連携を自動検証する

Nova5、FR5、SO-101 のうち1機種を選び、モデル生成から仮想環境での動作確認と停止までをホストの1つの端末から実行します。ホストには Git、Bash、ローカルの Docker Engine が必要です。ホスト側の ROS 2、Python、Foundation、実機は使いません。Viewer や個別の端末で操作する場合は[手動セットアップ](../development/docker.md#準備)を参照してください。

ホストでシミュレータを動かし、コンテナで ROS 2 を使いたい場合は、[Host + Docker の自動構築（実験版）](../advanced/README.md#host--docker)を参照してください。下記の `docker/arm.bash` はシミュレータもコンテナ内で起動します。

## 構築と動作確認

Ubuntu 24.04 x86_64 の通常ユーザーで、`docker version` にサーバーの情報が表示されることを確認します。次の例では新しいディレクトリに Robot Arm だけを clone します。既に clone している場合はリポジトリのルートからイメージ作成に進めます。

```bash
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd hakoniwa-robot-arm
./docker/create-docker-image.bash jazzy

robot=nova5  # nova5 / fr5 / so101
./docker/arm.bash check --robot "$robot"
./docker/arm.bash install --robot "$robot"
./docker/arm.bash test --robot "$robot"
```

- `check` はローカルイメージ内でビルドツール、ヘッダ、Jazzy のパッケージをオフラインで確認します。
- `install` は `./install.sh --robot <機種> --ros2 jazzy --headless --non-interactive` を実行します。依存の取得には外部への通信が必要です。Foundation と ROS 2 の Python は別々の環境に構築します。`[OK] Installed` が成功の目印です。
- `test` は `./test.sh --robot <機種> --ros2 jazzy --smoke` を実行します。Nova5 は仮想 Dobot サービス、FR5 と SO-101 は JointTrajectory と JointState の topic を使います。[Jazzy の試験内容](ros2.md)と同じ判定で、最後に `Launcher TERMINATED` を確認します。失敗時はコマンドが非ゼロで終了します。

イメージは3機種で共用します。別の機種を試すときは `robot=fr5` などに変更し、`check` から繰り返します。Dockerfile を変更した場合はイメージを再作成してください。モデルや生成物はイメージに含まれません。

## 保存先と再実行

既定ではリポジトリの隣の `work-docker-arms/<機種>` がコンテナの `/workspace` に対応します。保存先の親を変える場合は、手順の前に `export HAKONIWA_DOCKER_ROOT=/absolute/path/to/docker-arms` を実行します。自分が所有する書き込み可能な専用ディレクトリを、Robot Arm の外に用意してください。パスにカンマは使用できません。

| 機種ごとのディレクトリ内 | 内容 |
| --- | --- |
| `hakoniwa-*` | 機種別の依存 checkout。Robot Arm 本体は実行時にホストから読み取り専用でマウント |
| `work/` | Foundation、Recipe、モデル、Jazzy の `ros2/`、構築記録 `standalone-versions.json` |
| `.ccache/` | コンパイル結果。上限は512 MB |
| `ros2-test-*/` | 試験ごとのログ。`test.log` と Plant、Bridge の標準出力・標準エラー |

コンテナはホストの UID と GID で実行します。ホストの `HAKONIWA_WORK_DIR`、`HAKONIWA_ROS2_WS` や手動手順の `work-docker-jazzy` は使用しません。同じ機種を同じ保存先で同時に構築しないでください。再実行時は同じ `install` コマンドを使います。依存の固定値や既存 checkout の扱いは[共通インストーラ](standalone.md)を参照してください。

## 試験の隔離と CI

試験ごとに `--network none`、専用の IPC 名前空間、Foundation の mmap と Launcher セッション用の一時ファイルシステムを使います。起動前にネットワーク名前空間がホストと異なり、インターフェイスがループバックだけであることを検査します。ホストのネットワークやデバイス、Docker ソケットを試験コンテナに渡しません。終了時には試験用コンテナを削除します。

[Docker Jazzy arms](../../.github/workflows/docker-only.yml) は Ubuntu 24.04 x86_64 の独立した runner で3機種を検査します。`docker-only` ではイメージを作成し、初回構築、再構築、記録の比較、動作と停止、ファイル所有者とコンテナの後片付けを確認します。`host-docker` は別の runner でホストとコンテナを2回構築し、動作と停止を確認します。手動実行では前回のコンパイルキャッシュを復元しません。失敗時にはジョブの最初のエラーと `docker-only-jazzy-<機種>-diagnostics` または `host-docker-jazzy-<機種>-diagnostics` を確認してください。診断ファイルは7日間保存し、モデルやセッションファイルは含めません。

ローカルの検証環境は Ubuntu 24.04.5 x86_64、Docker Engine 29.10.2、コンテナは Ubuntu 24.04 と ROS 2 Jazzy です。Docker Desktop、リモートの Docker デーモン、Humble、Viewer、実機はこの手順の検証対象外です。
