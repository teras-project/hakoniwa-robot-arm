# 動かないとき

- **画面が開かない** — `--headless` で構築した場合は停止後、そのオプションを外して再構築します。自動動作試験 `test.sh --smoke` は画面なしで起動し、自動停止します。
- **構築記録が見つからない** — 既定の生成先は `../work-standalone/<robot>`、ゲームパッドは `../work-gamepad/<robot>`、Humble は `../work-ros2-humble/<robot>`、Jazzy は `../work-ros2/<robot>` です。起動・停止にも構築時の `--gamepad` または `--ros2`、指定した場合は `--work-dir` を付けます。環境変数で指定した場合は各コマンドに `--inherit-env` を付け、`HAKONIWA_ROS2_WS` を指定した場合はその値も合わせます。
- **起動エラー** — `status` で状態を確認します。起動済みなら二重に起動せず、必要に応じて `stop` で終了します。起動前にはセッションがないため、`status` と `stop` はエラーになります。
- **ログを確認する** — 作業先の `recipes/<robot>-joint-trajectory-control/logs/` に各プロセスの出力、同じ Recipe の `runtime/launcher-session.json.log` に Launcher のログがあります。セッションファイルには認証情報が含まれるため公開しないでください。

Linux の Docker-only では [docker/arm.bash の手順](../installation/docker.md)を使用します。

[箱庭単体の操作](standalone.md) · [ROS 2 の操作とログ](ros2.md#エラーの調査) · [インストーラの使い方](../installation/README.md)
