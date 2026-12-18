# Ubuntu 24.04 と macOS でロボットアームを自動構築する

Nova5 (`nova5`)、FR5 (`fr5`)、SO-101 (`so101`) から1機種を選び、ROS 2 なしで実行する環境を作ります。[コマンド一覧と各オプション](../README.md)も参照してください。

## 1. ホストを準備する

通常のホスト端末で、利用する OS の準備を実行します。OS パッケージを導入するのはこの段階だけです。

### Ubuntu 24.04

```bash
sudo apt update
sudo apt install -y git ruby python3.12 python3.12-venv python3.12-dev \
  build-essential binutils cmake libboost-dev libgl1-mesa-dev libglfw3-dev
```

### macOS（Apple Silicon）

arm64 のターミナルで Xcode Command Line Tools を用意します。`xcode-select -p` で開発ツールの場所が表示されない場合は `xcode-select --install` を実行し、インストールを完了してください。[Homebrew](https://brew.sh/ja/) の導入後、案内に従って `brew` を使えるようにします。

```bash
uname -m  # arm64
brew install ruby python@3.12 cmake boost glfw
```

Git、コンパイラ、`otool` は Xcode Command Line Tools を利用できます。`install.sh` と `test.sh` は `brew --prefix` を基準に Homebrew の Ruby と CPython 3.12 を選び、Boost と GLFW の探索先を設定します。シェルの設定にライブラリのパスを追記する必要はありません。Foundation のライブラリは選択した作業領域から読み込みます。

### 共通の手順

新しい作業ディレクトリに Robot Arm を clone します。既に clone 済みなら同じリポジトリを使えます。

```bash
mkdir -p hakoniwa-robot-arm-workspace
cd hakoniwa-robot-arm-workspace
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd hakoniwa-robot-arm
```

## 2. 構築して確認する

### Viewer で見る場合

画面のある環境で実行します。`robot` を使ってすべてのコマンドに同じ機種を渡します。

```bash
robot=nova5
./install.sh --robot "$robot" --check
./install.sh --robot "$robot"
./run.sh --robot "$robot" start
./run.sh --robot "$robot" status
```

`RUNNING` を確認し、デモを見終わったら `./run.sh --robot "$robot" stop` で停止します。次回は[起動コマンド](../run.md)から始められます。

### 画面なしで自動試験する場合

以下の構成を選んだ場合は手順3へ進みます。

```bash
robot=nova5
./install.sh --robot "$robot" --check
./install.sh --robot "$robot" --headless --non-interactive
```

- `--check` はホストのツールとヘッダを確認して終了します。通信や環境の構築は行いません。
- `--robot` の既定は `nova5` です。機種ごとの [Recipe とモデル](../../reference/robots.md) を使います。
- `--headless` は Launcher と CMake の両方で Viewer を無効にします。Viewer が必要なら省略し、[run.sh の操作手順](../run.md)で表示を確認してください。CI では Viewer、ゲームパッド、実機は確認しません。macOS で ROS 2 コンテナを併用する場合は [host+docker](../host-docker/setup.md) を参照してください。
- `--non-interactive` は標準入力を閉じ、Git と pip の入力待ちを無効にします。構築には GitHub と Python パッケージへのアクセスが必要です。

インストーラは固定した依存リポジトリを準備し、Business Pack の Workspace で Runtime Recipe の準備、Foundation の検査、Model Forge、Launcher 生成、ビルド、機種別の `doctor` を実行します。最後に依存バージョンを照合し、`[OK] Installed` と生成先が表示されれば構築完了です。`install.sh` はここまでで終了します。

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

観測時間の上限はデモの長さに5秒を加えた値です。未受信や動かなかった関節はエラーに表示されます。起動や送信の失敗、MuJoCo の数値異常は生成先の `recipes/<robot>-joint-trajectory-control/logs/` にある `*-plant.out`、`*-plant.err`、`*-trajectory-sender.out`、`*-trajectory-sender.err` を確認してください。停止に失敗した場合は、同じ生成先で[操作手順](../run.md)の状態確認と停止を行います。

## 生成先と再実行

既定の生成先はリポジトリの隣の `work-standalone/<robot>` です。手動手順の `work-host` とは独立しています。変更する場合は構築前に `export HAKONIWA_WORK_DIR=/absolute/path/to/work` を実行し、以降も同じ端末で操作します。生成先を他機種や ROS 2 と共有しないようにしてください。

作業ディレクトリを変えても、Robot Arm と同じ親にある依存リポジトリは共有されます。インストーラは以下のように取得先を選びます。

- 通常は Robot Arm の隣に取得します。既存の checkout は SHA が一致し、未コミットの変更や未追跡ファイルがなく、サブモジュールも揃っている場合に再利用します。
- 既存のものが異なる場合はそのまま残し、生成先の `sources/<robot>/` に取得します。Business Pack は隣の Foundation を参照するため、どれか1つが異なる場合はこの一式を別途取得します。分離して取得したものは再実行時にも優先されます。
- `HAKONIWA_COMPOSER`（旧名 `HAKONIWA_BUSINESS_PACK_ROOT`）、`HAKONIWA_ROBOT_RUNTIME_ROOT`、`HAKONIWA_MUJOCO_ROBOTS_ROOT`、`HAKONIWA_MBODY_REGISTRY_ROOT` には既存の checkout の絶対パスを指定できます。明示した取得先や分離先の SHA が違う場合、または Foundation のインストール記録が古い場合は停止します。エラーの機種名、対象、期待値、実際の値を確認し、環境変数を見直すか新しい `HAKONIWA_WORK_DIR` を指定してください。
- `run.sh start` と `test.sh --smoke` は起動前に3機種とも `standalone-versions.json` の機種、依存リポジトリ、モデルの取得元と SHA を現在の指定と照合します。依存の取得やモデルの再生成は行いません。構築記録がない場合や指定が異なる場合は `install.sh` を再実行してください。モデルの指定を変えた場合、Nova5 と SO-101 は同じ生成先で再構築でき、FR5 は手動調整を保護するため新しい生成先が必要です。

失敗時は `error:` に示す工程と直前のコマンドの出力を確認してください。不足パッケージや接続先を修正したら、同じコマンドを再実行できます。手元の関節制限と上流の定義が異なる場合は、設定を上書きせず停止します。モデル本体や変換結果の扱いは[モデル管理方針](../../license/robot-models.md)を参照してください。

## 依存バージョンの確認と更新

構築に成功すると生成先に `standalone-versions.json` ができます。Robot Arm の HEAD、依存リポジトリの指定 URL と実際の SHA、モデルの取得定義、MuJoCo の版を記録します。Robot Arm 自体は現在の checkout を維持します。ローカルの未コミット変更は HEAD に含まれません。

| 対象 | 固定値や取得元の管理場所 |
| --- | --- |
| 3機種共通の Business Pack、Foundation 4部品、MuJoCo Robots、MBody Registry | [versions/standalone.json](../../../versions/standalone.json) に SHA を集約。Foundation の取得元は固定した Business Pack の `catalog/foundation-components.json`、その他の Recipe 依存の取得元は各 Recipe を参照 |
| Robot Runtime | [Nova5](../../../recipes/nova5/nova5-joint-trajectory-control.yaml) は `teras-project`、[FR5](../../../recipes/fr5/fr5-joint-trajectory-control.yaml) と [SO-101](../../../recipes/so101/so101-joint-trajectory-control.yaml) は `hakoniwalab` の URL と SHA を機種別に指定 |
| モデル | [sources/models](../../../sources/models) の各機種の `source.yaml`。FR5 は取得時に `model-forge/fr5/source.json` を保存。取得定義の変更時や、記録のない旧環境に原本・調整済み URDF が残っている場合は[新しい生成先を使用](../../../sources/models/fr5/README.md) |
| MuJoCo | 固定した MuJoCo Robots の `MUJOCO_VERSION.txt`。実行ファイルのリンク先を Ubuntu では `readelf -d`、macOS では `otool -L` で検査し、Nova5 と FR5 では `recipes/<robot>/model-forge-requirements.txt` で導入した Python 版も照合 |

`install.sh` が Recipe の実行前に固定した checkout を用意するため、手動操作と共用の Recipe や Business Pack の `plan` には `main` や `unpinned` が残ります。構築後は各 checkout と Foundation のインストール記録（`source_revision`）を検査します。OS パッケージや Python の推移的依存までは固定しません。[tools/dobot/versions.json](../../../tools/dobot/versions.json) は ROS 2 の Dobot サービス用で、Nova5 のモデル取得には使いません。

### 上流の最新版を試す

通常の回帰試験と分けるため、まず別の親ディレクトリに検証用の clone を作ります。次は Business Pack の例です。通常のホスト端末で Robot Arm のリポジトリから実行します。

```bash
trial=$(mktemp -d)
git clone --no-local . "$trial/hakoniwa-robot-arm"
cd "$trial/hakoniwa-robot-arm"
git ls-remote --exit-code https://github.com/hakoniwalab/hakoniwa-business-pack.git refs/heads/main
```

1. 検証用 clone の `versions/standalone.json` で `hakoniwa-business-pack` の値を表示された40桁の SHA に置き換えます。ほかの依存を試す場合も、上表の管理場所で対象だけを変更します。MuJoCo を更新する場合は Forge の Python 版も揃えます。
2. 変更を検証用ブランチにコミットし、同じコミットを各機種につき2つの空の親ディレクトリに clone します。既存の取得先や生成先を指す環境変数を外し、各 clone で手順2と3を実行します。スモークテストは同一ホストで1つずつ実行してください。
3. 同じ機種の2つの `standalone-versions.json` を `diff -u` で比較し、差分がないことを確認します。さらに同じ生成先で再インストールして、記録が変わらないことを確認します。
4. 3機種で `doctor`、動作、停止が成功した組み合わせを更新用 PR にします。更新前後の SHA と試験結果を記載し、失敗した場合は従来の固定値で再現するかを切り分けます。

## 開発時の軽量テスト

Ubuntu 24.04 で次を実行すると、[GitHub Actions](../../../.github/workflows/standalone.yml) の `lightweight` ジョブと同じテストを再現できます。

```bash
sudo apt install -y git ruby cmake python3.12 python3-pytest python3-yaml
./tools/tests/run_lightweight.sh
```

対象は CI のテスト選択・週次報告、インストーラ、起動・停止コマンド、3機種の Recipe と関節設定、FR5 の正規化、SO-101 のモデル検査、動作と停止の判定、CMake 設定、ROS 2 と Dobot のオフラインテストです。対象ファイルは [実行スクリプト](../../../tools/tests/run_lightweight.sh) に列挙し、スキップ時は理由を表示します。Foundation、取得済みモデル、ROS 2 の実行環境、実機は不要です。

## 機種別の GitHub Actions と失敗時の調査

[CI の実行方針](../../ci.md)に従い、PR では軽量テストと影響先を選択し、`main` への push と週次実行では Ubuntu 24.04 および macOS 15（Apple Silicon、arm64）の全3機種を検証します。OS と機種ごとに専用の runner を割り当て、空の作業領域から4並列でビルドします。失敗した場合も他の試験は続行します。各ジョブの `Record host tools and resolved revisions` に OS と CPU の情報を記録します。macOS では `sw_vers` と `sysctl` の出力でバージョンと CPU 名を確認できます。

PR、`main`、週次実行では C/C++ のコンパイル結果を OS、CPU アーキテクチャ、機種ごとに ccache で再利用します。兄弟リポジトリ、Foundation のインストール先、モデル、CMake のビルドディレクトリは毎回作り直します。GitHub Actions の `Restore compiler cache` で復元の成否を、`Report ccache statistics` の `Hits` と `Misses` で今回のコンパイル結果の再利用状況を確認できます。

キャッシュを使わずに検証する場合は、Actions → Standalone arms → Run workflow で `use_ccache` をオフのまま実行します。オンにすると PR と同じ設定になります。

`Install from scratch` のログで初回の `standalone-versions.json` を確認できます。`Repeat the same installation` では再インストール後の記録との差分を検査します。同じ試験をローカルで行うには、機種ごとに新しい親ディレクトリを用意して手順1から始め、手順2の画面なしのインストールを同じ引数で2回実行してから手順3に進みます。CI はその後に `run.sh` で起動・状態確認・停止も行います。

失敗した場合はジョブの最初のエラーと `standalone-<os>-<robot>-diagnostics` を確認してください。保存期間は7日です。

| ファイル | 調べる内容 |
| --- | --- |
| `versions.log` | ホストのツールと取得したリポジトリのコミット |
| `standalone-versions.json` | 初回構築が成功したときの依存リポジトリ、モデルの取得定義、MuJoCo の版 |
| `ccache.log` | ccache を有効にしたジョブのヒット数とミス数 |
| `check.log`、`install.log`、`reinstall.log` | ホストの不足パッケージ、取得、Forge、ビルド、再実行時のエラー |
| `smoke.log`、Plant と送信プロセスの標準出力・標準エラー | 起動状態、軌道送信、JointState と終了確認 |

ログは実行した工程のものだけが残ります。モデル、変換結果、認証情報を含むセッションファイルは収集対象から外しています。
