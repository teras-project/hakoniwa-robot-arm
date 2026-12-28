# macOS・Ubuntu・WSL2 で Excavator を手動構築する

Ubuntu 24.04・macOS（Apple Silicon）で走行とアーム動作を試す場合は [`install.sh --robot excavator`](../../installation/standalone.md#mathscavator9000-の移動モデル) を使えます。以下は Recipe を工程ごとに実行する手順です。

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

macOS、Ubuntu 24.04 native、WSL2 Ubuntu 24.04でMathScavator9000をheadless実行する手順です。端末はbashの`host-hako`、作業ディレクトリは明記がない限り`hakoniwa-business-pack`ルートです。

### 1. 共通前提とcheckout

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 通常のHost terminal |
| 実行ディレクトリ | checkoutを置く親ディレクトリ |
| この作業の入力成果物 | Git、CPython 3.12、Ruby、CMake、C++ toolchain |
| この作業のゴール | Business PackとRobot Armが同じ親にcloneされる。 |

[Ubuntu](../../installation/standalone.md#ubuntu-2404) または [macOS](../../installation/standalone.md#macosapple-silicon) の OS パッケージだけを用意してここへ戻ります。WSL2 では Ubuntu のパッケージを使います。次に、[2リポジトリを取得](../../development/manual-build.md#cloneと依存リポジトリ)し、その親ディレクトリから箱庭 Workspace に入ります。

```bash
cd hakoniwa-robot-arm
source profiles/tool-env/enter-host-hako.bash
```

新しいpromptが`(host-hako) (hako)`で始まり、`pwd`が`hakoniwa-business-pack`なら成功です。command not foundやclone失敗はNGです。

### 2. FoundationとRuntime Recipe

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`ルート |
| この作業の入力成果物 | clone済みcheckout |
| この作業のゴール | `excavator-joint-trajectory-control`のFoundationと依存がSATISFIEDになる。 |

```bash
python3.12 tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/excavator/excavator-joint-trajectory-control.yaml
```

先頭に`Recipe plan:`が表示され、`error:`で終了しなければOKです。未導入の依存が`MISSING`と表示されるのは正常で、次のconfigureで準備します。

```bash
python3.12 tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/excavator/excavator-joint-trajectory-control.yaml
python tools/workspace.py doctor
python tools/recipe.py doctor \
  --recipe ../hakoniwa-robot-arm/recipes/excavator/excavator-joint-trajectory-control.yaml
```

doctorに`Foundation: SATISFIED`が表示され、doctorの出力に`[NG]`、`MISSING`、`error:`が一つもなければ成功です。いずれかがあればNGです。

### 3. Model Forge

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`ルートからRobot Armルートへ移動 |
| この作業の入力成果物 | 準備済みFoundation |
| この作業のゴール | bucket-proxy venvと`excavator.mobile.xml`が生成される。 |

```bash
python tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/excavator/excavator-model-forge.yaml
python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/excavator/excavator-model-forge.yaml
cd ../hakoniwa-robot-arm
python tools/install_excavator_bucket_proxy_tools.py
python tools/recipe/excavator.py forge
test -f "$HAKONIWA_WORK_DIR/model-forge/excavator/install/excavator.mobile.xml"
```

`Excavator bucket-proxy tools are ready.`と`Excavator forge complete.`が表示され、`test`が0なら成功です。

## ビルド

[セットアップ](#準備)の続きとして、headless Runtimeをbuildします。

`host-hako`端末を閉じた場合は、通常のHost terminalで`hakoniwa-robot-arm`ルートへ移動し、`source ../work-host/profiles/activate-host-hako.bash`で開き直してから`cd ../hakoniwa-robot-arm`で戻ります。

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`ルート |
| この作業の入力成果物 | Forge済みMJCFとRuntime Recipe |
| この作業のゴール | headless実行ファイルとLauncherを生成し、doctorを通す。 |

```bash
python tools/recipe/excavator.py configure --headless
python tools/recipe/excavator.py build --headless
python tools/recipe/excavator.py doctor
```

`Mode            : headless`が表示され、doctorに`[NG]`、`MISSING`、`error:`がなければ成功です。build errorまたはdoctorのNGは次へ進めない条件です。[起動・動作確認](#起動と停止)へ進みます。

### 任意: Viewer build（未確認）

```bash
python tools/recipe/excavator.py configure
python tools/recipe/excavator.py build
python tools/recipe/excavator.py doctor
```

この経路は未確認です。`Mode            : viewer`とdoctor成功を確認してください。

## 起動と停止

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`ルート |
| この作業の入力成果物 | doctor済みheadless Runtime |
| この作業のゴール | 自動smokeを完了し、Launcher sessionを停止する。 |

```bash
python tools/recipe/excavator.py smoke
python tools/recipe/excavator.py stop
python tools/recipe/excavator.py status
```

次の実出力がすべて出て、最後のstatusが`TERMINATED`なら成功です。

```text
[OK] MathScavator9000 Excavator accepted the Launcher-managed command input.
[OK] MathScavator9000 Excavator completed the Launcher-managed Twist sequence.
[OK] MathScavator9000 Excavator applied non-zero crawler wheel controls.
[OK] MathScavator9000 Excavator moved without chassis jump or tip-over.
[OK] No MuJoCo numerical-instability marker was observed for MathScavator9000 Excavator during the smoke window.
```

いずれかの`[OK]`欠落、`simulation is unstable`、`nan, inf or huge value`、停止後の`RUNNING`はNGです。

### 任意: Viewer run（未確認）

Viewer構成をbuildした後に実行します。

```bash
python tools/recipe/excavator.py start
python tools/recipe/excavator.py status
python tools/recipe/excavator.py stop
python tools/recipe/excavator.py status
```

起動後が`RUNNING`、停止後が`TERMINATED`ならLifecycleは成功です。Viewer表示と動作は未確認です。
