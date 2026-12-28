# 箱庭単体でシミュレータを動かす

リポジトリのルートで、構築時と同じ機種を指定します。既定は `nova5` です。同時に起動するのは1機種に限り、試験や再構築の前には停止します。

以下の Viewer の例は Nova5（`nova5`）、FR5（`fr5`）、SO-101（`so101`）、[iiwa 14](../advanced/iiwa14.md)（`iiwa14`）向けです。Excavator は [走行・アーム動作の試験と起動・停止](../installation/standalone.md#mathscavator9000-の移動モデル)を参照してください。

## Ubuntu・macOS でデモを見る

[前提パッケージ](../installation/standalone.md)を準備し、画面のある端末で以下を実行します。Viewer の有無は**構築時**に決まります。すでに Viewer 付きで構築してある場合、次回は機種の指定と `start` から始められます。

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

[PowerShell の準備](../installation/windows.md)を済ませ、リポジトリのルートで実行します。次の例では FR5 を選びます。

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

## Viewer の操作

`p` で一時停止と再開、`r` でリセット、`q` または Esc で Viewer を閉じます。Viewer を閉じた後も `stop` を実行し、`status` で Launcher の状態を確認してください。

[動かないとき](troubleshooting.md) · [ROS 2 Humble・Jazzy から操作する場合](ros2.md)
