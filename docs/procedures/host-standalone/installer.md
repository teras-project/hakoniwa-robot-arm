# Ubuntu 24.04 でロボットアームを自動構築する

Nova5 (`nova5`)、FR5 (`fr5`)、SO-101 (`so101`) から1機種を選び、ROS 2 なしで実行する環境を作ります。手動で工程別に進める場合は[セットアップ](setup.md)を参照してください。

## 1. ホストを準備する

通常のホスト端末で実行します。OS パッケージを導入するのはこの段階だけです。

```bash
sudo apt update
sudo apt install -y git ruby python3.12 python3.12-venv python3.12-dev \
  build-essential cmake libboost-dev libgl1-mesa-dev libglfw3-dev
```

新しい作業ディレクトリに Robot Arm を clone します。既に clone 済みなら同じリポジトリを使えます。

```bash
mkdir -p hakoniwa-robot-arm-workspace
cd hakoniwa-robot-arm-workspace
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd hakoniwa-robot-arm
```

## 2. 構築して確認する

```bash
robot=nova5
./install.sh --robot "$robot" --check
./install.sh --robot "$robot" --headless --non-interactive
```

- `--check` はホストのツールとヘッダを確認して終了します。通信や環境の構築は行いません。
- `--robot` の既定は `nova5` です。機種ごとの [Recipe とモデル](../../reference/robots.md) を使います。
- `--headless` は Launcher と CMake の両方で Viewer を無効にします。Viewer が必要なら省略してください。
- `--non-interactive` は標準入力を閉じ、Git と pip の入力待ちを無効にします。構築には GitHub と Python パッケージへのアクセスが必要です。

不足している Business Pack を隣に取得し、Workspace の `run` で Runtime Recipe の準備、Foundation の検査、Model Forge、Launcher 生成、ビルド、機種別の `doctor` を実行します。最後に `[OK] Installed` と生成先が表示されれば構築完了です。シミュレータは起動しません。

## 3. シミュレータで動きを確認する

構築時と同じ機種と生成先を使います。実行中のデモは先に停止し、同一ホストでは1機種ずつ実行してください。

```bash
./test.sh --robot "$robot" --smoke
```

`doctor` の後、画面なしで標準デモを起動します。`observed motion` に6関節が並び、最後に `Launcher TERMINATED` が表示されて終了コードが 0 なら成功です。Viewer 付きで構築していた場合は `--headless` を付けて再構築してください。

| 機種 | 固有の確認内容 |
| --- | --- |
| Nova5 | Forge 用の MuJoCo と Runtime が指定するバージョンが一致し、6軸が動く |
| FR5 | [既知の URDF 参照不整合](../../../sources/models/fr5/README.md)を初回に作業コピーで補正し、6軸が動く |
| SO-101 | MJCF の参照メッシュと `SHA256SUMS` を検査し、アーム5軸とグリッパーが動く |

デモは始点に戻るため、実行中に共有メモリの JointState を約20ミリ秒間隔で読みます。各関節で始点から最も離れた指令を基準に、その方向に20%以上進み、観測値の最大と最小の差が指令変位の10%以上になることを確認します。これは静止や微小な揺れを除くための判定です。軌道追従精度の評価には使えません。

観測時間の上限はデモの長さに5秒を加えた値です。未受信や動かなかった関節はエラーに表示されます。起動や送信の失敗、MuJoCo の数値異常は生成先の `recipes/<robot>-joint-trajectory-control/logs/` にある `*-plant.out`、`*-plant.err`、`*-trajectory-sender.out`、`*-trajectory-sender.err` を確認してください。停止に失敗した場合は、同じ生成先で[操作手順](operation.md)の状態確認と停止を行います。

## 生成先と再実行

既定の生成先はリポジトリの隣の `work-standalone/<robot>` です。手動手順の `work-host` とは独立しています。変更する場合は構築前に `export HAKONIWA_WORK_DIR=/absolute/path/to/work` を実行し、以降も同じ端末で操作します。生成先を他機種や ROS 2 と共有しないようにしてください。

既存の Business Pack を指定する場合は `HAKONIWA_COMPOSER` にルートの絶対パスを設定します。隣の Robot Runtime が選択機種の Recipe と異なる場合、生成先の `sources/<robot>/` に対応する Runtime を取得します。明示指定した `HAKONIWA_ROBOT_RUNTIME_ROOT` が不一致なら停止します。

失敗時は `error:` に示す工程と直前のコマンドの出力を確認してください。不足パッケージや接続先を修正したら、同じコマンドを再実行できます。手元の関節制限と上流の定義が異なる場合は、設定を上書きせず停止します。モデル本体や変換結果の扱いは[モデル管理方針](../../license/robot-models.md)を参照してください。

## 開発時の軽量テスト

Ubuntu 24.04 で次を実行すると、[GitHub Actions](../../../.github/workflows/standalone.yml) の `lightweight` ジョブと同じテストを再現できます。

```bash
sudo apt install -y git ruby cmake python3.12 python3-pytest python3-yaml
./tools/tests/run_lightweight.sh
```

対象はインストーラ、3機種の Recipe と関節設定、FR5 の正規化、SO-101 のモデル検査、動作と停止の判定、CMake 設定、ROS 2 と Dobot のオフラインテストです。対象ファイルは [実行スクリプト](../../../tools/tests/run_lightweight.sh) に列挙し、スキップ時は理由を表示します。Foundation、取得済みモデル、ROS 2 の実行環境、実機は不要です。

## 機種別の GitHub Actions と失敗時の調査

PR、`main` への push、手動実行で、軽量テストと3機種のジョブがそれぞれ動きます。各機種に専用の Ubuntu 24.04 runner を割り当て、空の作業領域から4並列でビルドします。1機種が失敗しても他機種の試験を続けます。3機種の各ジョブが成功したことを個別に確認してください。

PR と `main` では C/C++ のコンパイル結果を機種ごとに ccache で再利用します。兄弟リポジトリ、Foundation のインストール先、モデル、CMake のビルドディレクトリは毎回作り直します。GitHub Actions の `Restore compiler cache` で復元の成否を、`Report ccache statistics` の `Hits` と `Misses` で今回のコンパイル結果の再利用状況を確認できます。

キャッシュを使わずに検証する場合は、Actions → Standalone arms → Run workflow で `use_ccache` をオフのまま実行します。オンにすると PR と同じ設定になります。

同じ試験をローカルで行うには、機種ごとに新しい親ディレクトリを用意して手順1から始め、手順2のインストールを同じ引数で2回実行してから手順3に進みます。

失敗した場合はジョブの最初のエラーと `standalone-<robot>-diagnostics` を確認してください。保存期間は7日です。

| ファイル | 調べる内容 |
| --- | --- |
| `versions.log` | ホストのツールと取得したリポジトリのコミット |
| `ccache.log` | ccache を有効にしたジョブのヒット数とミス数 |
| `check.log`、`install.log`、`reinstall.log` | ホストの不足パッケージ、取得、Forge、ビルド、再実行時のエラー |
| `smoke.log`、Plant と送信プロセスの標準出力・標準エラー | 起動状態、軌道送信、JointState と終了確認 |

ログは実行した工程のものだけが残ります。モデル、変換結果、認証情報を含むセッションファイルは収集対象から外しています。
