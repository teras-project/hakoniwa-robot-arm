# Windows で Nova5 を手動構築する

[準備](#準備) → [ビルド](#ビルド) → [起動と停止](#起動と停止)

## 準備

> [手動構築](README.md)を選んだ場合の手順です。通常の導入は[インストーラ](../installation/windows.md)、導入後の操作は [run.ps1](../operation/standalone.md#windows-native-で操作する)を使います。

Nova5 RuntimeとMuJoCo ViewerをWindows Host上でnative実行し、ROS 2を使わずに箱庭単体で動作確認するための準備手順です。PowerShellで実行します。

端末: Windows HostのPowerShell。clone時は両repositoryの親ディレクトリ、以降は`hakoniwa-business-pack`のrepository rootを使用します。`powershell`ブロックは実行コマンド、表示結果は手順の成功条件を確認するためのものです。

Windows共通の前提とvcpkgの準備は、hakoniwa-business-packの
[Getting Started「4.2 Windows 11（x64）」](https://github.com/hakoniwalab/hakoniwa-business-pack/blob/main/docs/getting-started-ja.md#42-windows-11x64)
を正とします。この文書では、その手順をNova5用のRecipe IDと実行順へ具体化します。

### 1. Hostの前提を準備する

次を用意します。

- Git
- CPython 3.12（`python`で起動できること）
- Ruby 3.3（`ruby`で起動できること）
- CMake 3.27以上
- Visual Studio 2022の「C++によるデスクトップ開発」
- 自分でcloneしたvcpkg
- vcpkgの`boost-asio:x64-windows`、`boost-beast:x64-windows`、`glfw3:x64-windows`

Visual Studioに同梱されたProgram Files配下のvcpkgではなく、書き込み可能な場所へcloneしたvcpkgを使用します。以下は`C:\hakoniwa\vcpkg`へ準備済みの場合の例です。

実行するコマンド（Windows Host PowerShell。vcpkgのパスは自分の環境に合わせる）:

```powershell
$vcpkgRoot = 'C:\hakoniwa\vcpkg'
& "$vcpkgRoot\vcpkg.exe" install `
  boost-asio:x64-windows `
  boost-beast:x64-windows `
  glfw3:x64-windows

python --version
ruby --version
cmake --version
git --version
```

BoostはEndpointとBridge、GLFWはMuJoCo Viewerのbuildに必要です。RubyはRecipe YAMLの読み込みに使用します。Python 3.12、Ruby 3.3、CMake、Gitのversionが表示され、vcpkgが正常終了すれば前提はOKです。

### 2. checkoutを準備する

同じ親ディレクトリへBusiness Packと本リポジトリをcloneします。例では両者の親を`C:\work\hakoniwa-robot-arm-workspace`とします。親ディレクトリを用意し、その場所でPowerShellを開いて`Get-Location`の結果を確認してから実行してください。

```powershell
Get-Location
```

親ディレクトリでなければ、正しい場所でPowerShellを開き直してください。確認できたら実行します。

```powershell
git clone https://github.com/hakoniwalab/hakoniwa-business-pack.git
git clone https://github.com/teras-project/hakoniwa-robot-arm.git
```

その他の依存リポジトリはRecipeが必要に応じて取得します。

### 3. vcpkgをFoundationへ登録する

以降は`hakoniwa-business-pack`のrepository rootでPowerShellを開き、`Get-Location`の結果を確認してから実行します。`recipe.py configure`より前に、Nova5 Recipe用のFoundation toolchainとしてvcpkgを保存します。

```powershell
Get-Location
```

`hakoniwa-business-pack`のrepository rootであることを確認してから実行します。

```powershell
$vcpkgRoot = 'C:\hakoniwa\vcpkg'

python tools\foundation.py toolchain `
  --recipe-id nova5-joint-trajectory-control `
  --vcpkg-root $vcpkgRoot

Get-Content .\work\foundation\config\toolchain.json
```

出力の`vcpkg_root`が指定した絶対パスなら登録完了です。この設定からEndpoint、Bridge、Nova5 RuntimeのCMakeへ`vcpkg.cmake`と`x64-windows` tripletが渡されます。親PowerShellの`VCPKG_ROOT`設定には依存しません。

### 4. FoundationとRuntime Recipeを準備する

PowerShellでは対話Bash profileを使用せず、Workspaceの非対話`run`操作を使用します。

実行するコマンド（Windows Host PowerShell、`hakoniwa-business-pack`のrepository root）:

```powershell
python tools\workspace.py run -- python tools\recipe.py plan `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-joint-trajectory-control.yaml

python tools\workspace.py run -- python tools\recipe.py configure `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-joint-trajectory-control.yaml

python tools\workspace.py doctor
python tools\workspace.py run -- python tools\recipe.py doctor `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-joint-trajectory-control.yaml
```

Foundationと各依存が`SATISFIED`になればOKです。生成物は既定で`hakoniwa-business-pack\work\`以下へ配置されます。

Nova5 RecipeはCore本体を1つの`hako.dll`にする構成（`core_shared: true`）を要求します。この構成を要求する前のRecipeで作ったFoundationがある場合、planに`hakoniwa-core-pro`の`INCOMPATIBLE`が表示されます。これは想定どおりです。上の`recipe.py configure`がCore PROと依存するEndpoint、Bridge、Pythonを再buildし、Core PROのdoctorに`Windows Core library: shared hako.dll`が表示されます。

### 5. Model Forge Recipeを準備する

実行するコマンド（Windows Host PowerShell、`hakoniwa-business-pack`のrepository root）:

```powershell
python tools\workspace.py run -- python tools\recipe.py configure `
  --recipe ..\hakoniwa-robot-arm\recipes\nova5\nova5-model-forge.yaml

python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py forge

Test-Path .\work\model-forge\nova5\install\nova5.contact.xml
```

最後に`True`が表示されればMJCF生成は完了です。次は[Windows native箱庭単体ビルド](#ビルド)へ進みます。

## ビルド

[Windows native箱庭単体セットアップ](#準備)の完了後、PowerShellで実行します。実行ディレクトリは`hakoniwa-business-pack`のrepository rootです。

端末: Windows HostのPowerShell（`hakoniwa-business-pack`のrepository root）。`powershell`ブロックは実行コマンド、表示結果は手順の成功条件を確認するためのものです。

### 1. Launcherと環境付きモデルを生成する

実行するコマンド（Windows Host PowerShell、作業ディレクトリの確認）:

```powershell
Get-Location
```

`hakoniwa-business-pack`のrepository rootであることを確認してから実行します。

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py configure `
  --environment --realtime-sync-cycle-msec 50
```

出力の`Mode`が`viewer`、`ROS 2 TCP`が`disabled`なら箱庭単体用の構成です。

### 2. Viewer付きRuntimeをbuildする

実行するコマンド（Windows Host PowerShell、`hakoniwa-business-pack`のrepository root）:

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py build

Test-Path .\work\recipes\nova5-joint-trajectory-control\build\bin\robot-arm-hakoniwa-asset.exe
```

初回buildではMuJoCo 3.16.0のWindows packageを取得します。最後に`True`が表示されればOKです。

### 3. 起動前検査を行う

実行するコマンド（Windows Host PowerShell、`hakoniwa-business-pack`のrepository root）:

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py doctor
```

全項目が`[OK]`なら[Windows native箱庭単体の起動・動作確認](#起動と停止)へ進みます。

## 起動と停止

[Windows native箱庭単体ビルド](#ビルド)の完了後、PowerShellで実行します。実行ディレクトリは`hakoniwa-business-pack`のrepository rootです。

端末: Windows HostのPowerShell（`hakoniwa-business-pack`のrepository root）。`powershell`ブロックは実行コマンド、表示結果と`text`ブロックは手順の成功条件やログを確認するためのものです。

### 1. Nova5とMuJoCo Viewerを起動する

実行するコマンド（Windows Host PowerShell、作業ディレクトリの確認）:

```powershell
Get-Location
```

`hakoniwa-business-pack`のrepository rootであることを確認してから実行します。

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py start

python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py status
```

次を確認します。

- `Nova5 demo is running in the background.`と表示される。
- `status`が`RUNNING`を返す。
- MuJoCo Viewerが開く。
- 自動送信される約9.5秒の5点軌道でNova5が動き、最後に初期姿勢へ戻る。

Viewerでは`p`でpause/resume、`r`でreset、`h`でhelpを表示できます。Launcher管理下で終了するため、通常はViewerだけを閉じず、次のstop操作を使用します。

ログの保存先は`work\recipes\nova5-joint-trajectory-control\logs\`と`work\recipes\nova5-joint-trajectory-control\runtime\launcher-session.json.log`です。

`nova5-trajectory-sender.out`に`Successfully sent JointTrajectory PDU.`があり、`nova5-plant.out`と`nova5-plant.err`に`simulation is unstable`や`nan, inf or huge value`がなければ正常です。

### 2. 終了する

実行するコマンド（Windows Host PowerShell、`hakoniwa-business-pack`のrepository root）:

```powershell
python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py stop

python tools\workspace.py run -- python `
  ..\hakoniwa-robot-arm\tools\recipe\nova5.py status
```

`status`が`TERMINATED`を返せば停止完了です。Launcher sessionに記録されたプロセスだけを停止し、PythonやViewerプロセスを一括終了しないでください。
