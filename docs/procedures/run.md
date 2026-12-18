# インストールしたシミュレータを動かす

Nova5（`nova5`）、FR5（`fr5`）、SO-101（`so101`）から構築済みの機種を選びます。既定は `nova5` です。リポジトリのルートで操作してください。ホストでは同時に1機種だけ起動し、試験や再構築の前には停止します。

## Ubuntu・macOS でデモを見る

[前提パッケージ](host-standalone/installer.md)を準備し、画面のある端末で以下を実行します。Viewer の有無は**構築時**に決まります。すでに Viewer 付きで構築してある場合、次回は機種の指定と `start` から始められます。

```bash
robot=nova5
./install.sh --robot "$robot"
./run.sh --robot "$robot" start
./run.sh --robot "$robot" status
```

`RUNNING` と表示され、MuJoCo Viewer 上で選んだアームがデモ軌道に沿って動きます。見終わったら同じ端末で停止し、`TERMINATED` を確認します。

```bash
./run.sh --robot "$robot" stop
./run.sh --robot "$robot" status
```

再開するときは `./run.sh --robot "$robot" start` を実行します。端末を開き直したら再び `robot=nova5` などを設定してください。Workspace に手動で入る必要はありません。

## Windows native で操作する

[PowerShell の準備](windows-host-standalone/installer.md)を済ませ、リポジトリのルートで実行します。次の例では FR5 を選びます。

```powershell
$robot = 'fr5'
.\install.ps1 --robot $robot
.\run.ps1 --robot $robot start
.\run.ps1 --robot $robot status
```

動作を確認したら停止します。

```powershell
.\run.ps1 --robot $robot stop
.\run.ps1 --robot $robot status
```

各コマンドの終了コードは `$LASTEXITCODE` で確認できます。Windows CI の検証対象は画面なしの構成です。

## Ubuntu で ROS 2 Jazzy から操作する

[Jazzy の構築](host-ros2/installer.md)を完了し、ROS や仮想環境を有効にしていない端末から起動します。構築時に `--headless` を付けた場合は画面を表示しません。

```bash
robot=so101
./run.sh --robot "$robot" --ros2 jazzy start
./run.sh --robot "$robot" --ros2 jazzy status
```

ここで起動するのはシミュレータとホスト側の TCP Bridge です。ROS 2 から指令が届くまでアームは待機します。[別端末で ROS 側の Bridge を起動して関節状態を受信する手順](host-ros2/installer.md#手動で起動と受信を確認する)に進んでください。全端末で同じ機種を選びます。Nova5 は仮想 Dobot サービス、FR5 と SO-101 は topic を使います。実機ドライバは起動しません。

ROS 側のノードを Ctrl+C で終了してから、最初の端末で停止します。Nova5 は [仮想サービス終了時の注意](host-ros2/installer.md#停止する)も確認してください。

```bash
./run.sh --robot "$robot" --ros2 jazzy stop
./run.sh --robot "$robot" --ros2 jazzy status
```

## 動かないとき

- **画面が開かない** — `--headless` で構築した場合は停止後、そのオプションを外して再構築します。自動動作試験 `test.sh --smoke` は画面なしで起動し、自動停止します。
- **構築記録が見つからない** — 既定の生成先は `../work-standalone/<robot>`、Jazzy は `../work-ros2/<robot>` です。`HAKONIWA_WORK_DIR` を指定した場合は起動・停止にも同じ値を使います。Jazzy では `HAKONIWA_ROS2_WS` も構築時の値に合わせます。
- **起動エラー** — `status` で状態を確認します。起動済みなら二重に起動せず、必要に応じて `stop` で終了します。起動前にはセッションがないため、`status` と `stop` はエラーになります。
- **ログを確認する** — 作業先の `recipes/<robot>-joint-trajectory-control/logs/` に各プロセスの出力、同じ Recipe の `runtime/launcher-session.json.log` に Launcher のログがあります。セッションファイルには認証情報が含まれるため公開しないでください。

Linux の Docker-only では [docker/arm.bash の手順](docker-only/installer.md)を使用します。
