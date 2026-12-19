# Windows x64 でロボットアームを自動構築する

Windows 11 x64 の PowerShell から Nova5、FR5、SO-101 のいずれかを選び、箱庭単体で実行します。WSL、Docker、ROS 2 は使いません。[コマンド一覧](README.md)も参照してください。

## 1. 開発環境を準備する

- Git for Windows、CPython 3.12 x64（pip、venv、開発用ヘッダを含む）、Ruby 3.3 を PATH に登録します。
- Visual Studio 2022 または 2026 の「C++ によるデスクトップ開発」と Windows SDK を導入します。CMake は VS 2022 で 3.27 以上、[VS 2026 で 4.2 以上](https://cmake.org/cmake/help/latest/generator/Visual%20Studio%2018%202026.html) を PATH に登録します。
- PowerShell で次を実行して x64 の開発環境に入ります。作業先は MSBuild のパス長制限を考慮して短い場所を選びます。

```powershell
$vs = & "${env:ProgramFiles(x86)}\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products '*' -version '[17.0,19.0)' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
Import-Module "$vs\Common7\Tools\Microsoft.VisualStudio.DevShell.dll"
Enter-VsDevShell -VsInstallPath $vs -SkipAutomaticLocation -DevCmdArguments '-arch=amd64 -host_arch=amd64'
```

書き込み可能な vcpkg を使用します。既に用意している場合は `VCPKG_ROOT` の設定から実行します。端末を開き直したときも開発環境と環境変数を設定してください。

```powershell
git clone https://github.com/microsoft/vcpkg.git C:\vcpkg
& C:\vcpkg\bootstrap-vcpkg.bat
$env:VCPKG_ROOT = 'C:\vcpkg'
& "$env:VCPKG_ROOT\vcpkg.exe" install boost-asio:x64-windows boost-beast:x64-windows glfw3:x64-windows
```

## 2. リポジトリを取得して前提条件を確認する

既に clone してある場合はリポジトリのルートに移動し、機種の指定から実行してください。

```powershell
git clone https://github.com/teras-project/hakoniwa-robot-arm.git C:\h\hakoniwa-robot-arm
Set-Location C:\h\hakoniwa-robot-arm
$robot = 'nova5'  # nova5 / fr5 / so101
.\install.ps1 --robot $robot --check
```

## 3. Viewer または画面なしの試験を選ぶ

### Viewer を使う

```powershell
.\install.ps1 --robot $robot
.\run.ps1 --robot $robot start
.\run.ps1 --robot $robot status
```

`RUNNING` を確認し、見終わったら `.\run.ps1 --robot $robot stop` で停止してください。次回は [run.ps1 の操作手順](../operation/standalone.md)で再開できます。

### 画面なしで自動試験する

```powershell
.\install.ps1 --robot $robot --headless --non-interactive
.\test.ps1 --robot $robot --smoke
```

各コマンドは `$LASTEXITCODE` が 0 なら成功です。失敗したらその段階で止めて、表示された原因を修正してから同じコマンドを再実行します。機種を変える場合は `$robot` の設定から繰り返します。試験は同じホスト上で1機種ずつ実行してください。

`--check` ではツールや vcpkg のヘッダをオフラインで確認します。構築時に vcpkg を機種別の Foundation に登録し、3機種とも共有 Core と callback DLL を使用します。ビルド構成は Release です。実行ファイルのインポートと、同じディレクトリの `mujoco.dll` のバージョンを確認します。既定の生成先は `..\work-standalone\<robot>` です。各コマンドの `--work-dir`（従来の環境変数を使う場合は `--inherit-env` と `HAKONIWA_WORK_DIR`）で変更する場合は機種ごとに空の別ディレクトリを用意します。

`observed motion` に6関節が並び、最後に `Launcher TERMINATED` と表示されることを確認します。モデルの準備、動作の判定、依存の固定と更新については [共通の手順](standalone.md) を参照してください。

## 自動検証の範囲

[Windows standalone arms](../../.github/workflows/windows.yml) で Windows Server 2025 x64 のクリーンな runner を機種ごとに割り当てます。画面なしの構築を2回実行し、`standalone-versions.json` が一致することを確認してから動作試験と `run.ps1` による起動・状態確認・停止を行います。OS、CPU、開発ツールのバージョンと構築結果は各ジョブのログに記録します。失敗時は `windows-<robot>-diagnostics` に生成済みの検証記録と動作ログを7日間保存します。

### 検証した環境

[2026-12-18 の実行](https://github.com/teras-project/hakoniwa-robot-arm/actions/runs/50202505139) で使用した構成です。各ジョブでは初回構築と同じコマンドで再実行し、6関節の動作と停止も確認しました。

| 項目 | 構成 |
| --- | --- |
| ホスト | Windows Server 2025 Datacenter 10.0.26100、x64 |
| シェルとランタイム | PowerShell 7.6.11、CPython 3.12.10、Ruby 3.3.14 |
| ビルド | Visual Studio 2026、MSVC 19.52.37032、CMake 4.5.0、vcpkg 2026-11-30 |
| シミュレーション | MuJoCo 3.16.0、headless |

この試験では未構築の `test.ps1` が終了コード 1、不正な機種名を指定した `install.ps1` が終了コード 2 を返すことも確認します。新しいインストーラの Windows 11 および Visual Studio 2022 での実行、Viewer、ゲームパッド、実機の操作、Windows host+Docker は別途確認が必要です。
