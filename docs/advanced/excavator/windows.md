# Windows で Excavator を手動構築する

Windows native の `install.ps1` は Excavator に対応していません。以下では PowerShell で Recipe を直接実行します。

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

Windows HostのPowerShellで実行します。Windows共通前提はBusiness Packの[Getting Started「4.2 Windows 11（x64）」](https://github.com/hakoniwalab/hakoniwa-business-pack/blob/main/docs/getting-started-ja.md#42-windows-11x64)を正とします。

### 1. checkoutとvcpkg

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Windows Host PowerShell |
| 実行ディレクトリ | 任意のPowerShell。手順内で`C:\work\hakoniwa-robot-arm-workspace`を作成して移動する |
| この作業の入力成果物 | Python 3.12、Ruby 3.3、CMake、VS 2022、Git、書込可能なvcpkg |
| この作業のゴール | 2リポジトリをcloneし、Excavator Foundationへvcpkgを登録する。 |

vcpkgはNova5手順と同じ例`C:\hakoniwa\vcpkg`に置きます。Getting Started「4.2」の例は`D:\vcpkg`ですが、ここでは`C:\hakoniwa\vcpkg`へ読み替えます。準備済みならclone部分は自動で省略されます。vcpkgの`install`は初回に10分程度かかり、準備済みなら短時間で終わります。

ユーザー環境変数`VCPKG_ROOT`が別のvcpkgを指している場合、vcpkgが不一致の警告を表示します。この手順では`--vcpkg-root`で明示するため、警告は無視して構いません。

```powershell
New-Item -ItemType Directory -Force C:\work\hakoniwa-robot-arm-workspace | Out-Null
Set-Location C:\work\hakoniwa-robot-arm-workspace
if (-not (Test-Path C:\hakoniwa\vcpkg\vcpkg.exe)) {
  git clone https://github.com/microsoft/vcpkg.git C:\hakoniwa\vcpkg
  & C:\hakoniwa\vcpkg\bootstrap-vcpkg.bat -disableMetrics
}
git clone https://github.com/hakoniwalab/hakoniwa-business-pack.git
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
cd .\hakoniwa-business-pack
$vcpkgRoot = 'C:\hakoniwa\vcpkg'
& "$vcpkgRoot\vcpkg.exe" install `
  boost-asio:x64-windows `
  boost-beast:x64-windows `
  glfw3:x64-windows
python tools\foundation.py toolchain `
  --recipe-id excavator-joint-trajectory-control `
  --vcpkg-root $vcpkgRoot
Get-Content .\work\foundation\config\toolchain.json
```

`vcpkg_root`が指定した絶対パスなら成功です。vcpkg installまたはtoolchain登録の失敗はNGです。

### 2. Foundation、Runtime、Forge

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Windows Host PowerShell |
| 実行ディレクトリ | `hakoniwa-business-pack`ルート |
| この作業の入力成果物 | cloneとtoolchain設定 |
| この作業のゴール | 両Recipe、bucket-proxy venv、Excavator MJCFを準備する。 |

初回はFoundationのbuildを含むため、全体で20〜25分程度かかります。

```powershell
python tools\workspace.py run -- python tools\recipe.py plan `
  --recipe ..\hakoniwa-robot-arm\recipes\excavator\excavator-joint-trajectory-control.yaml
python tools\workspace.py run -- python tools\recipe.py configure `
  --recipe ..\hakoniwa-robot-arm\recipes\excavator\excavator-joint-trajectory-control.yaml
python tools\workspace.py doctor
python tools\workspace.py run -- python tools\recipe.py doctor `
  --recipe ..\hakoniwa-robot-arm\recipes\excavator\excavator-joint-trajectory-control.yaml
python tools\workspace.py run -- python tools\recipe.py configure `
  --recipe ..\hakoniwa-robot-arm\recipes\excavator\excavator-model-forge.yaml
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\install_excavator_bucket_proxy_tools.py
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py forge
Test-Path .\work\model-forge\excavator\install\excavator.mobile.xml
```

doctorにNGがなく、`Excavator forge complete.`と最後に`True`が表示されれば成功です。

Excavator RecipeはWindowsで、共有callback assets runtimeと、Core本体を1つの`hako.dll`にする構成（`callback_assets_shared: true`、`core_shared: true`）を要求します。この構成を要求しないRecipeで作ったFoundationがある場合、planに`hakoniwa-core-pro`の`INCOMPATIBLE`が表示されます。これは想定どおりで、上の`recipe.py configure`がCore PROと依存するEndpoint、Bridge、Pythonを再buildします。

## ビルド

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Windows Host PowerShell |
| 実行ディレクトリ | `hakoniwa-business-pack`ルート |
| この作業の入力成果物 | [セットアップ](#準備)済みRecipeとMJCF |
| この作業のゴール | headless Excavator exeを生成しdoctorを通す。 |

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py configure --headless
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py build --headless
Test-Path .\work\recipes\excavator-joint-trajectory-control\build\bin\robot-excavator-hakoniwa-asset.exe
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py doctor
```

`Mode            : headless`、`True`が表示され、doctorにNGがなければ成功です。

### 任意: Viewer build（未確認）

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py configure
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py build
```

## 起動と停止

| 項目 | 内容 |
| --- | --- |
| 実行端末 | Windows Host PowerShell |
| 実行ディレクトリ | `hakoniwa-business-pack`ルート |
| この作業の入力成果物 | doctor済みheadless Excavator Runtime |
| この作業のゴール | smoke完了後にLauncher sessionを停止する。 |

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py smoke
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py stop
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py status
```

smokeが次の5行をすべて表示し、stop後のstatusが`TERMINATED`なら成功です。`[NG]`または`error:`が表示された場合はNGです。

```text
[OK] MathScavator9000 Excavator accepted the Launcher-managed command input.
[OK] MathScavator9000 Excavator completed the Launcher-managed Twist sequence.
[OK] MathScavator9000 Excavator applied non-zero crawler wheel controls.
[OK] MathScavator9000 Excavator moved without chassis jump or tip-over.
[OK] No MuJoCo numerical-instability marker was observed for MathScavator9000 Excavator during the smoke window.
```

### 任意: Viewer run（未確認）

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py start
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py status
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py stop
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\excavator.py status
```

起動後`RUNNING`、停止後`TERMINATED`がLifecycleの成功条件です。Viewer表示は未確認です。
