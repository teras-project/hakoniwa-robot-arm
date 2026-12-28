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
    <td align="center">ショベルカーの掘削（実験的・別手順）</td>
  </tr>
</table>

## 対応機種

- **DOBOT Nova5**（`--robot nova5`）— 6軸アーム。ROS 2 では仮想 Dobot サービスで操作
- **FAIRINO FR5**（`--robot fr5`）— 6軸アーム。ROS 2 のトピックで関節軌道を指令
- **SO-101 follower**（`--robot so101`）— アーム5軸とグリッパー。[`--sensors`](docs/development/sensors.md) で手首の力覚と LiDAR を利用可能。GIF の[把持デモ](docs/examples/so101-grasp.md)は別手順で準備し、[把持を検証](docs/examples/so101-grasp.md#把持の再生試験)
- **KUKA LBR iiwa 14**（`--robot iiwa14`）— [7関節のデモと手首の力覚センサーの試験](docs/advanced/iiwa14.md)
- **MathScavator9000 Excavator**（`--robot excavator`）— [箱庭単体のデモ](docs/installation/standalone.md#mathscavator9000-の移動モデル)で6輪の台車と4関節のアームが動作。[実験的な掘削](docs/advanced/excavator/README.md)は別手順

[機種別の対応プラットフォームと共通機能](docs/reference/robots.md)から、自動構築・手動構築の手順や各機種の実例を確認できます。

## 対応プラットフォーム

Nova5・FR5・SO-101 は次の全構成で[インストーラ](docs/installation/README.md)を使えます。Excavator と iiwa 14 は Ubuntu 24.04・macOS（Apple Silicon）の箱庭単体で自動構築できます。

- 箱庭単体 — [Ubuntu 24.04](docs/installation/standalone.md#ubuntu-2404)・[macOS（Apple Silicon）](docs/installation/standalone.md#macosapple-silicon)・[Windows 11 x64](docs/installation/windows.md)
- ROS 2 連携 — [Ubuntu 22.04 + Humble、Ubuntu 24.04 + Jazzy](docs/installation/ros2.md)
- 画面なしのコンテナ試験 — [Linux + ローカル Docker Engine](docs/installation/docker.md)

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

格子の床や柱などの周辺環境は既定で有効です。アームだけを表示するには、停止後に `./install.sh --robot nova5 --environment no` で再構築します。元に戻すには `--environment yes` を指定します。

次回はリポジトリのルートで `./run.sh --robot nova5 start` を実行します。別の機種を試すには `robot=fr5` または `robot=so101` に変更し、構築から繰り返してください。[起動・状態確認・停止](docs/operation/README.md)

## 自動試験と ROS 2 連携

**画面なしで自動確認する場合**は、構築時に `--headless` を付けます。たとえば `./install.sh --robot fr5 --headless` の後に `./test.sh --robot fr5 --smoke` を実行すると、動きを確認して自動で停止します。[CI の検証範囲](docs/development/ci.md)も参照してください。

[Ubuntu で ROS 2 から操作する場合](docs/operation/ros2.md)は `install.sh` と `run.sh` に `--ros2 humble` または `--ros2 jazzy` を付け、シミュレータの起動後に別端末で ROS 側の Bridge を起動します。

## さらに試す

- [利用ガイド](docs/README.md) — インストール、起動と停止、トラブルシューティング
- [SO-101 の非同期 RPC](docs/development/rpc-services.md) — Ubuntu で ServoJ・Stop・GetAngle の通信を試す
- [実例](docs/examples/README.md) — ゲームパッド、SO-101 のキューブ把持、独自の ROS 2 ノード
- [応用構成](docs/advanced/README.md) — 実機接続、Host + Docker、ショベルカー
- [構成と仕組み](docs/design/architecture.md) — 箱庭と MuJoCo の連携
- [開発ガイド](docs/development/README.md) — 手動構築、設定変更、テスト

## ライセンスとモデルの出典

本リポジトリ独自のコード・設定・文書には [Apache License 2.0](LICENSE) が適用されます。[依存ソフトウェア](docs/license/dependencies.md)と[ロボットモデル](docs/license/robot-models.md)には各提供元の条件が適用されます。モデル本体と変換結果は同梱していません。
