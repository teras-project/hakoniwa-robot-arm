# hakoniwa-robot-arm

[English](README.md) | 日本語

箱庭と MuJoCo でロボットアームを動かし、関節の状態を確認できます。実機を用意せずに、単体のデモや ROS 2 からの制御を試せます。

<table>
  <tr>
    <td align="center"><a href="docs/operation/standalone.md"><img src="docs/media/nova5.gif" width="270" alt="DOBOT Nova5 following a joint trajectory"></a></td>
    <td align="center"><a href="docs/examples/so101-grasp.md"><img src="docs/media/so101-pick-and-place.gif" width="270" alt="SO-101 picking up a cube and placing it to the side"></a></td>
    <td align="center"><a href="docs/advanced/excavator/README.md"><img src="docs/media/excavator.gif" width="270" alt="MathScavator9000 excavator digging"></a></td>
  </tr>
  <tr>
    <td align="center">DOBOT Nova5 の関節軌道</td>
    <td align="center">SO-101（把持デモ・別手順）</td>
    <td align="center">ショベルカー（実験的・別手順）</td>
  </tr>
</table>

## クイックスタート

Ubuntu 24.04 または macOS（Apple Silicon）で、Nova5 のデモを **MuJoCo Viewer** に表示します。画面のある端末で [OS ごとの前提パッケージ](docs/installation/standalone.md#1-ホストを準備する)を準備してください。ROS 2 と Docker は不要です。インストーラが Business Pack とモデルを取得し、機種ごとに構築します。

```bash
mkdir -p hakoniwa-robot-arm-workspace
cd hakoniwa-robot-arm-workspace
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd hakoniwa-robot-arm
robot=nova5
./install.sh --robot "$robot"
./run.sh --robot "$robot" start
```

アームが自動で動き始めます。見終わったら同じ端末で停止し、`TERMINATED` を確認します。

```bash
./run.sh --robot "$robot" stop
./run.sh --robot "$robot" status
```

次回はリポジトリのルートで `./run.sh --robot nova5 start` を実行します。別の機種を試すには `robot=fr5` または `robot=so101` に変更し、構築から繰り返してください。[起動・状態確認・停止](docs/operation/README.md)

## インストーラの対応範囲

下表は DOBOT Nova5、FAIRINO FR5、SO-101 follower の3機種に共通です。各ガイドに前提条件とコマンドを掲載しています。

| やりたいこと | 環境 | 使うコマンド |
| --- | --- | --- |
| [箱庭単体で動かす](docs/installation/standalone.md) | Ubuntu 24.04・macOS（Apple Silicon） | `install.sh`、`run.sh` |
| [Windows で動かす](docs/installation/windows.md) | Windows x64・PowerShell | `install.ps1`、`run.ps1` |
| [ROS 2 から操作する](docs/installation/ros2.md) | Ubuntu 24.04・Jazzy | `install.sh`、`run.sh` に `--ros2 jazzy` を指定 |
| [コンテナ内で動作確認する](docs/installation/docker.md) | Linux・ローカル Docker Engine | `docker/arm.bash`（画面なし） |

**画面なしで自動確認する場合**は、構築時に `--headless` を付けます。たとえば `./install.sh --robot fr5 --headless` の後に `./test.sh --robot fr5 --smoke` を実行すると、動きを確認して自動で停止します。[CI の検証範囲](docs/development/ci.md)も参照してください。

Nova5 は仮想 Dobot サービス、FR5 と SO-101 は topic で ROS 2 と連携します。Ubuntu ホストではシミュレータを起動した後、別端末で ROS 側の Bridge を起動します。

## さらに試す

- [利用ガイド](docs/README.md) — インストール、起動と停止、トラブルシューティング
- [実例](docs/examples/README.md) — ゲームパッド、SO-101 のキューブ把持、独自の ROS 2 ノード
- [応用構成](docs/advanced/README.md) — 実機接続、Host + Docker、ショベルカー
- [構成と仕組み](docs/design/architecture.md) — 箱庭と MuJoCo の連携
- [開発ガイド](docs/development/README.md) — 手動構築、設定変更、テスト

## ライセンスとモデルの出典

本リポジトリ独自のコード・設定・文書には [Apache License 2.0](LICENSE) が適用されます。[依存ソフトウェア](docs/license/dependencies.md)と[ロボットモデル](docs/license/robot-models.md)には各提供元の条件が適用されます。モデル本体と変換結果は同梱していません。
