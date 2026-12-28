# Ubuntu 24.04 と macOS でロボットアームを自動構築する

[ホストを準備](#1-ホストを準備する)してから、Nova5（`nova5`）、FR5（`fr5`）、SO-101（`so101`）、[iiwa 14](../advanced/iiwa14.md)（`iiwa14`）の[関節デモ](#2-構築して確認する)か、[Excavator の走行とアーム動作](#mathscavator9000-の移動モデル)を選びます。ROS 2 は不要です。[コマンド一覧と各オプション](README.md)も参照してください。

## DualSense で手動操作する

[手順1でホストを準備](#1-ホストを準備する)してから、リポジトリのルートで実行します。対象は Apple Silicon Mac と Ubuntu 24.04 native の Nova5・FR5・SO-101 です。WSL、Windows、Docker、ROS 2、共有構成、Excavator、iiwa 14 ではインストーラの `--gamepad` は使えません。

### コントローラーなしで動作を試験する

```bash
robot=nova5  # fr5 または so101 も指定可能
./install.sh --robot "$robot" --gamepad --headless --non-interactive
./test.sh --robot "$robot" --gamepad --smoke
```

CI と同じ疑似入力を Joy に変換し、第1関節が両方向に動くことを JointState で確認します。`[OK] DualSense Joy moved ... in both directions` が表示され、終了コードが 0 なら成功です。残りの関節の割り当ては[単体テスト](../../tools/tests/test_arm_gamepad.py)で確認します。

### Viewer で操作する

画面のある端末で次を実行します。上の試験の後も、Viewer 用に `--headless` を外して構築し直します。

```bash
robot=nova5  # fr5 または so101
./install.sh --robot "$robot" --gamepad
```

DualSense を USB または Bluetooth で接続してから起動します。認識されない場合は他のパッドを外し、最初の機器として接続し直してください。

```bash
./run.sh --robot "$robot" --gamepad start
./run.sh --robot "$robot" --gamepad status
```

[機種別のボタン割り当て](../examples/gamepad.md#操作方法)を参照し、L1 を押しながらスティックを動かします。操作を終えたら停止します。

```bash
./run.sh --robot "$robot" --gamepad stop
```

### 自動デモに戻す

ゲームパッドの既定の作業先は `../work-gamepad/<robot>` です。自動デモの `../work-standalone/<robot>` はそのまま残ります。自動デモを Viewer 付きで構築済みなら次の install は省略できます。

```bash
./install.sh --robot "$robot"
./run.sh --robot "$robot" start
./run.sh --robot "$robot" stop
```

`--work-dir` で同じ場所を使う場合は、モードを切り替えるたびに停止してから新しい設定で構築します。すべてのコマンドに同じ `--work-dir` を付けてください。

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

Git、コンパイラ、`otool` は Xcode Command Line Tools を利用できます。`install.sh`、`run.sh`、`test.sh` は `brew --prefix` を基準に Homebrew の Ruby と CPython 3.12 以上を選び、Boost と GLFW の探索先を設定します。シェルの設定にライブラリのパスを追記する必要はありません。Foundation のライブラリは選択した作業領域から読み込みます。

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

`RUNNING` を確認し、デモを見終わったら `./run.sh --robot "$robot" stop` で停止します。次回は[起動コマンド](../operation/standalone.md)から始められます。

### 画面なしで自動試験する場合

以下の構成を選んだ場合は手順3へ進みます。

```bash
robot=nova5
./install.sh --robot "$robot" --check
./install.sh --robot "$robot" --headless --non-interactive
```

- `--check` はホストのツールとヘッダを確認して終了します。通信や環境の構築は行いません。
- `--robot` の既定は `nova5` です。機種ごとの [Recipe とモデル](../reference/robots.md) を使います。
- `--headless` は Launcher と CMake の両方で Viewer を無効にします。Viewer が必要なら省略し、[run.sh の操作手順](../operation/standalone.md)で表示を確認してください。CI のゲームパッド試験では疑似入力を使います。Viewer、物理コントローラー、実機の操作は CI の対象外です。macOS で ROS 2 コンテナを併用する場合は [host+docker](../advanced/host-docker/macos-linux.md#準備) を参照してください。
- `--non-interactive` は標準入力を閉じ、Git と pip の入力待ちを無効にします。構築には GitHub と Python パッケージへのアクセスが必要です。

インストーラは固定した依存リポジトリを準備し、Business Pack の Workspace で Runtime Recipe の準備、Foundation の検査、Model Forge、Launcher 生成、ビルド、機種別の `doctor` を実行します。最後に依存バージョンを照合し、`[OK] Installed` と生成先が表示されれば構築完了です。`install.sh` はここまでで終了します。

### 複数機種をまとめて構築する

`--robot` の代わりに `--list` を指定すると、未構築の機種も含めて状態と作業先を表示します。作業先の作成や変更は行いません。同じ構成で `--all` を指定すると、表示された順に構築し、最初の失敗で停止します。

```bash
./install.sh --list
./install.sh --all --headless --non-interactive
```

Ubuntu 24.04・macOS（Apple Silicon）の箱庭単体では、Nova5、FR5、SO-101、Excavator（移動モデル）、iiwa 14 の順です。従来の3機種に加えて2機種のモデル取得とビルドがあるため、初回は時間とディスク容量が余分に必要です。1機種だけ使う場合は `--robot` で指定してください。

Windows native、`--shared-root`、`--ros2`、`--gamepad` の各対応環境では Nova5、FR5、SO-101 の3機種です。センサーや RPC を使う場合は `--robot` で対象機種を指定します。`--work-dir`、`--inherit-env`、`--clean` は `--list`、`--all` と併用できません。

## 3. シミュレータで動きを確認する

構築時と同じ機種と生成先を使います。実行中のデモは先に停止し、同一ホストでは1機種ずつ実行してください。

```bash
./test.sh --robot "$robot" --smoke
```

`doctor` の後、画面なしで標準デモを起動します。Nova5・FR5・SO-101 では `observed motion` に6関節、iiwa 14 では7関節が並び、最後に `Launcher TERMINATED` が表示されて終了コードが 0 なら成功です。Viewer 付きで構築していた場合は `--headless` を付けて再構築してください。

| 機種 | 固有の確認内容 |
| --- | --- |
| Nova5 | Forge 用の MuJoCo と Runtime が指定するバージョンが一致し、6軸が動く |
| FR5 | [既知の URDF 参照不整合](../../sources/models/fr5/README.md)を初回に作業コピーで補正し、6軸が動く |
| iiwa 14 | `joint1` から `joint7` が動く。`--sensors` を付けると[静止時の力覚も検査](../advanced/iiwa14.md) |
| SO-101 | MJCF の参照メッシュと `SHA256SUMS` を検査し、アーム5軸とグリッパーが動く |

デモは始点に戻るため、実行中に共有メモリの JointState を約20ミリ秒間隔で読みます。各関節で始点から最も離れた指令を基準に、その方向に20%以上進み、観測値の最大と最小の差が指令変位の10%以上になることを確認します。これは静止や微小な揺れを除くための判定です。軌道追従精度の評価には使えません。

観測時間の上限はデモの長さに5秒を加えた値です。未受信や動かなかった関節はエラーに表示されます。起動や送信の失敗、MuJoCo の数値異常は生成先の `recipes/<robot>-joint-trajectory-control/logs/` にある `*-plant.out`、`*-plant.err`、`*-trajectory-sender.out`、`*-trajectory-sender.err` を確認してください。停止に失敗した場合は、同じ生成先で[操作手順](../operation/standalone.md)の状態確認と停止を行います。

## 生成先と再実行

既定の生成先はリポジトリの隣の `work-standalone/<robot>` です。手動手順の `work-host` とは独立しています。変更する場合は install / run / test の各コマンドに `--work-dir /absolute/path/to/work` を指定します。以前の `HAKONIWA_WORK_DIR` などを使う場合は、各コマンドに `--inherit-env` を付けてください。生成先を他機種や ROS 2 と共有しないようにしてください。

作業ディレクトリを変えても、Robot Arm と同じ親にある依存リポジトリは共有されます。インストーラは以下のように取得先を選びます。

- 通常は Robot Arm の隣に取得します。既存の checkout は SHA が一致し、未コミットの変更や未追跡ファイルがなく、サブモジュールも揃っている場合に再利用します。
- 既存のものが異なる場合はそのまま残し、生成先の `sources/<robot>/` に取得します。Business Pack の取得先を決めた後、隣の Foundation に相違があれば Foundation の4部品をまとめて分けます。分離した取得先は再実行時も優先されます。[Foundation の取得先を指定](../development/dependencies.md#foundation-の取得先と更新候補の照合)する場合は `HAKONIWA_FOUNDATION_SOURCE_ROOT` と `--inherit-env` を使います。
- `--inherit-env` を付けると `HAKONIWA_COMPOSER`（旧名 `HAKONIWA_BUSINESS_PACK_ROOT`）、`HAKONIWA_ROBOT_RUNTIME_ROOT`、`HAKONIWA_MUJOCO_ROBOTS_ROOT`、`HAKONIWA_MBODY_REGISTRY_ROOT` には既存の checkout の絶対パスを指定できます。明示した取得先や分離先の SHA が違う場合、または Foundation のインストール記録が古い場合は停止します。エラーの機種名、対象、期待値、実際の値を確認し、環境変数を見直すか新しい `HAKONIWA_WORK_DIR` を指定してください。
- `run.sh start` と `test.sh --smoke` は起動前に `standalone-versions.json` の機種、依存リポジトリ、モデルの取得元と SHA を現在の指定と照合します。依存の取得やモデルの再生成は行いません。構築記録がない場合や指定が異なる場合は `install.sh` を再実行してください。モデルの指定を変えた場合も、旧版の作業先はそのまま残ります。

失敗時は `error:` に示す工程と直前のコマンドの出力を確認してください。不足パッケージや接続先を修正したら、同じコマンドを再実行できます。手元の関節制限と上流の定義が異なる場合は、設定を上書きせず停止します。モデル本体や変換結果の扱いは[モデル管理方針](../license/robot-models.md)を参照してください。

[依存バージョンの確認と更新](../development/dependencies.md) · [軽量テストと CI のログ](../development/ci.md#開発時の軽量テスト)

## 構築済み環境の診断と再ビルド

`./install.sh --robot nova5 --doctor` は既存の構築記録、依存元、MuJoCo、機種設定を確認します。依存元の取得やビルドは行いません。`--check` は構築前のホスト確認用です。

停止後に `./install.sh --robot nova5 --clean` を実行すると、対象機種の Recipe 内の CMake `build/` を削除して通常の構築を行います。Foundation、取得元、ログは削除しません。構築記録がない場合やセッションの停止を確認できない場合は既存のビルドを削除しません。再ビルドが失敗した場合は原因を解消し、通常の install を再実行してください。

どちらも構築時と同じ作業先と ROS 2 の指定を使用します。再構築時は `--headless` や `--environment no` も必要に応じて指定してください。

## 差分更新

通常の install は作業先の `install-state.json` を参照します。初回と旧版からの移行時は全工程を実行し、依存元と MuJoCo の検証が成功した後に記録します。記録がない場合や破損している場合も全工程を実行します。

- `./install.sh --robot nova5 --dry-run` で実行予定を確認できます。初回は全工程を表示します。既存の依存元が不足していると検証で停止するため、通常の install で取得してください。
- `./install.sh --robot nova5 --force` で全工程を再実行します。既存の CMake ビルドは残るため、コンパイラやシステムライブラリの入れ替え後に新規ビルドが必要なら `--clean` を使用します。

同じ構築オプションを毎回指定してください。入力や生成物に変更がない場合も依存元の照合と doctor は実行します。ROS 2 のホスト側ワークスペースは毎回構築します。更新中に別のシェルから同じ作業先を変更しないでください。

## 固定バージョンの変更

単体構成では、停止後に `git pull` して、構築時と同じオプションで install を再実行します。`--update` を明示しても同じ動作です。各依存元の最新ブランチには追従しません。

依存元の固定リビジョンやモデル取得元が変わると、作業先の `generations/<id>/` に別の環境を構築します。構築と検証が成功したときだけ `active-install.json` を切り替えます。run / test / install は同じ作業先の指定でこの記録を読みます。ログや構築記録は選択中の環境内にあります。旧環境の手動編集は新しい環境にコピーされません。

更新が失敗した場合は旧環境が残ります。旧環境で起動するには Robot Arm 側も対応するリビジョンに戻してください。既存の環境を自動削除しないため、空き容量を確保してください。ROS 2 の切り替えは [ROS 2 の更新手順](ros2.md)を参照してください。

### MuJoCo 3.16.0 の環境を 4.2.0 に更新する

上と同じ手順で更新できます。停止して `git pull` した後、構築時と同じオプションで install を実行してください。追加の操作は不要です。macOS arm64 の箱庭単体・画面なしの構成では、Nova5、FR5、SO-101 とショベルカーの更新と、更新後の動作を確認しました。

- 4.2.0 用の環境は `generations/<id>/` に作られ、3.16.0 の環境も残ります。両方を合わせた容量は1機種あたり約3 GB でした。
- モデルは 4.2.0 で作り直されます。FR5 では、当たり判定に専用の STL メッシュを使うようになります。以前は表示用のメッシュを共用していました。このため、台座と上腕が近い一部の姿勢で接触の有無が変わります。干渉の結果に依存する軌道は、更新後に確認し直してください。比較の詳細は [#84](https://github.com/teras-project/hakoniwa-robot-arm/issues/84) にあります。
- 手元で FR5 の `robot_visual.mesh_rgba` を変更している場合は、当たり判定用メッシュ（`base_link1` のように末尾に `1` が付く名前）にも同じ色を指定してください。指定しないと、表示用のメッシュと重なって白く見えます。

## Windows PowerShell での共有

単体構成と同じ x64 Developer PowerShell と vcpkg を用意し、MSBuild のパス長を抑えるためドライブ直下などの短い専用パスを使います。

```powershell
$root = 'C:\hs'
.\install.ps1 --shared-root $root --robot nova5 --headless
.\install.ps1 --shared-root $root --robot fr5 --headless
.\test.ps1 --shared-root $root --robot fr5 --smoke
.\run.ps1 --shared-root $root --robot nova5 start
.\run.ps1 --shared-root $root --robot nova5 stop
```

MSVC、SDK、アーキテクチャ、vcpkg の構成が変わると別の基盤を選択します。管理者権限が必要なリンクを使わず、実行ファイルと DLL を各機種のビルド先へまとめてコピーします。ログは `common/<id>/recipes/<robot>-joint-trajectory-control/logs/` にあります。共有先のファイルロック中や起動中は更新できません。停止して再試行してください。共有先の削除オプションは Windows 対象外です。

## 単体構成の共通基盤を試す（Linux / macOS / Windows）

停止後、専用の空ディレクトリを共有先として指定します。通常の機種別作業先からの自動移行は行いません。

```bash
root="$HOME/hako-shared"
./install.sh --shared-root "$root" --robot nova5 --headless
./install.sh --shared-root "$root" --robot fr5 --headless
./install.sh --shared-root "$root" --list
./test.sh --shared-root "$root" --robot fr5 --smoke
./run.sh --shared-root "$root" --robot nova5 start
./run.sh --shared-root "$root" --robot nova5 stop
```

- `common/<id>/` が Business Pack の作業先です。Foundation、Python とネイティブ実行ファイルを共有します。互換性のある実行ファイルがあれば `[REUSE] Runtime` を表示します。viewer の有無やソース変更で実行ファイルは分かれます。実行時にも必要なので common は削除できません。
- `robots/<robot>/<id>/` に構築記録を置き、Linux / macOS では機種ごとの Recipe およびモデルへのリンクを作ります。ログは `recipe/logs/` で確認できます。共有先は移動せず、同時に複数機種を起動しないでください。
- `--shared-root` は ROS 2、`--inherit-env`、`--work-dir`、`--clean` と併用できません。全工程の再実行には `--force` を使います。
- 共有先の3機種をまとめて構築するには `./install.sh --shared-root "$root" --all` を使います。`--shared-root` を省略すると[対象機種と作業先](#複数機種をまとめて構築する)が変わるので、一覧表示にも同じ共有先を指定してください。構築結果の診断には `--doctor` を使います。

### 共有先の削除（Linux / macOS）

`--shared-root` に指定した**全機種・全世代**が対象です。先に全機種を停止してください。まず `--dry-run` で一覧を確認し、実行するときに外します。各コマンドは削除だけを行い、自動で再構築しません。

```bash
root="$HOME/hako-shared"
./install.sh --shared-root "$root" --clean-cache --dry-run
./install.sh --shared-root "$root" --clean-common --dry-run
./install.sh --shared-root "$root" --clean-all --dry-run
```

- `--clean-cache` は CMake の中間オブジェクトだけを削除します。実行ファイルや MuJoCo、構築記録は残り、そのまま起動できます。
- `--clean-common` は Foundation と登録済み Runtime、機種別のビルド、構築記録を削除します。再び使う機種は同じ共有先に install してください。
- `--clean-all` はさらに生成設定、プロファイル、機種別リンクと、構築後に変更されていないモデル生成物を削除します。取得元、FR5 の normalized、ログ、手動編集されたモデル、管理用の登録情報は保持します。

構築中、セッションの停止が確認できない場合、登録情報がない旧世代や対象外へのパスを検出した場合は中止します。旧版の共有環境は削除前に同じバージョン・構成で各機種を再インストールして登録してください。通常の機種別作業先には従来の `--clean` を使用します。

## MathScavator9000 の移動モデル

Ubuntu 24.04・macOS（Apple Silicon）では[手順1](#1-ホストを準備する)の後、リポジトリのルートで次を実行します。既定の作業先は `../work-standalone/excavator` です。インストーラはバケットの衝突形状を生成する Python 環境もランタイムとは別に用意します。

```bash
./install.sh --robot excavator --headless --non-interactive
./install.sh --robot excavator --doctor
./test.sh --robot excavator --smoke
```

6輪の台車が前進・旋回して停止し、続いてアームが動きます。試験は車輪の駆動、車体の移動・姿勢・停止、4関節の動作、数値の安定性を確認して自動で終了します。`observed motion` に4関節が並び、`Launcher TERMINATED` が表示されて終了コードが 0 なら成功です。

起動と停止を個別に行う場合も同じ構築結果を使えます。`--headless` で構築した場合は画面が開きません。

```bash
./run.sh --robot excavator start
./run.sh --robot excavator status
./run.sh --robot excavator stop
./run.sh --robot excavator status
```

起動後は `RUNNING`、停止後は `TERMINATED` を確認します。失敗時は作業先の `recipes/excavator-joint-trajectory-control/logs/` で `excavator-plant` と `excavator-demo-sender` の出力を確認してください。

- [`--all` と `--list`](#複数機種をまとめて構築する) もこの移動モデルを対象にします。`--robot excavator` に `--shared-root`、`--ros2`、`--gamepad` は併用できません。
- `--environment yes` を付けても移動モデルを使います。[実験的な掘削と Windows native](../advanced/excavator/README.md)は手動で構築します。
- [CI](../../.github/workflows/standalone.yml) は両 OS で画面なしの再構築、動作試験、起動・停止を確認します。移動モデルの Viewer 表示は未確認です。[手動構築の確認状況](../../recipes/excavator/README.md#確認状況)も参照してください。
