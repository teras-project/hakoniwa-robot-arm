# 手動構築の準備と確認

[構成別の手順](README.md#手動構築)では Nova5 を例に、Recipe を工程ごとに実行します。インストーラで構築した環境を使う場合は [通常の起動と停止](../operation/README.md)へ進んでください。

## cloneと依存リポジトリ

インストーラ用や別構成の checkout と混ざらないように、空の親ディレクトリを用意します。Windows では選んだ構成の PowerShell 手順に clone が含まれるため、以下は不要です。

```bash
mkdir -p hakoniwa-robot-arm-workspace
cd hakoniwa-robot-arm-workspace
git clone https://github.com/hakoniwalab/hakoniwa-business-pack.git
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
```

Runtime Recipe の `configure` が Foundation、Robot Runtime、MuJoCo Robots を、Forge Recipe が MBody Registry を取得します。ROS 2 の依存は ROS workspace のビルド時に取得します。既存の checkout は変更がなければ指定のリビジョンに切り替わる場合があります。未コミットの変更があるときは停止します。[取得元とバージョンの確認](dependencies.md)も参照してください。

## 作業先

`HAKONIWA_WORK_DIR` に Foundation、Forge の成果物、実行ファイル、設定、ログ、セッションを生成します。ROS 2 の venv や colcon の出力は `HAKONIWA_ROS2_WS` に置きます。**異なる構成間でビルド済み環境を共有しないでください。**

| 手動構築の構成 | 既定の作業先 |
| --- | --- |
| Ubuntu・macOS のホスト | リポジトリの隣の `../work-host` |
| macOS・Linux の Host + Docker | ホストの `../work-host` をコンテナから `/workspace/work-host` で参照 |
| Windows native・Windows Host + Docker | `hakoniwa-business-pack\work`。Docker からは `/workspace/hakoniwa-business-pack/work` |
| Docker-only の対話操作 | コンテナ内の `/workspace/work-docker-jazzy` |

詳細は [環境 profile](../design/environment-profiles.md) と [設定変更の反映方法](../design/configuration-workflow.md)にあります。

## コードブロックと端末の読み方

`bash` と `powershell` は指定された端末で実行します。`text` は出力や配置の例です。`docker/run.bash`、`docker/attach.bash`、Workspace への入室などは新しいプロンプトを待ってから先へ進みます。

`host-hako` の子シェルと Docker のシェルは通常 `hakoniwa-business-pack` のルートで開きます。Robot Arm 側のコマンドを実行するときは `cd ../hakoniwa-robot-arm` で移動してください。初回の Foundation 構築は CPython 3.12、以降は Foundation の `python` を使います。ROS 端末ではシステムの `/usr/bin/python3` から作った専用 venv を使います。

## 端末の使い分け

- [箱庭単体](standalone.md)では `host-hako` の1端末で構築から終了まで操作します。
- [Ubuntu の手動 ROS 2 連携](ros2.md#起動と停止)ではシミュレータ、Bridge、監視、指令に4端末を使います。`host-ros-build` は構築時専用です。インストーラを使った [Jazzy の操作例](../operation/ros2.md)は監視と指令を兼ねるため3端末です。
- [Host + Docker](../advanced/README.md)ではシミュレータだけをホストで動かします。[Docker-only の対話操作](docker.md#起動と停止)では同じコンテナ内に4つのシェルを開きます。

## 工程ごとの確認

| 操作 | 次に進める条件 |
| --- | --- |
| `plan` | `Recipe plan:` が表示され、エラーがない。初回構築前は生成物が `MISSING` でもよい |
| `configure` | 指定したモードで Launcher や profile が生成される |
| `build` | 指定した構成の実行ファイルが生成される |
| `doctor` | 手順で指定した段階で `[NG]`、`MISSING`、`error:` がない |
| `start`・`stop` | `status` が起動後は `RUNNING`、終了後は `TERMINATED` を返す |

Nova5 の実行ファイルは作業先の `recipes/nova5-joint-trajectory-control/build/bin/` にあります。通常は `robot-arm-hakoniwa-asset`、Dobot 用の追加ビルドでは `robot-arm-dobot-asset` を確認します。画面なしで動かす場合、手動の Bash 手順では `python tools/recipe/nova5.py configure` の構成別オプションに `--headless` を加え、ビルドも `python tools/recipe/nova5.py build --headless` で行います。センサを使うときは [実装とライブラリの選択](sensors.md)も必要です。

## 仮想環境での確認と終了

[Dobot の操作手順](../reference/dobot-services.md)で `/dobot_bringup_ros2/srv/GetAngle`、`/dobot_bringup_ros2/srv/MovJ` と `/joint_states_robot` を確認します。Viewer の一時停止中はサービスがタイムアウトすることがあります。**公式デモの 50° の移動を実機や `both` に送らないでください。** 終了時はロボットを無効化し、ROS プロセスを Ctrl+C で終了してから、選んだ構成の手順で Launcher を停止します。

動作に問題がある場合は、作業先の `recipes/nova5-joint-trajectory-control/` にある `logs/` と `runtime/launcher-session.json.log` を確認してください。認証情報を含むセッションファイルは公開しないでください。
