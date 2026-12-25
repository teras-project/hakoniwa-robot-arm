# MathScavator9000 Excavator Recipe

MathWorksの公開MathScavator9000モデルから、移動可能な6輪差動走行モデルと4関節の箱庭Runtimeを生成・実行するRecipeです。

## 確認状況

[箱庭単体の CI](../../.github/workflows/standalone.yml) は Ubuntu 24.04・macOS（Apple Silicon）で、6輪の走行と停止、4関節の動作、数値安定性、終了を画面なしで試験します。手動構築では macOS、WSL2 Ubuntu 24.04、Windows 11 native で走行と停止、macOS で4関節の動作も確認済みです。移動モデルの Viewer 表示は未確認です。ROS 2 と Docker-only のインストーラは Excavator に対応していません。

## 実行手順

- [Ubuntu・macOS の自動構築と動作試験](../../docs/installation/standalone.md#mathscavator9000-の移動モデル)は `install.sh`、`test.sh`、`run.sh` に `--robot excavator` を指定します。
- Recipe を直接実行する場合は [macOS・Ubuntu・WSL2](../../docs/advanced/excavator/standalone.md#準備) または [Windows native PowerShell](../../docs/advanced/excavator/windows.md#準備) の手動手順を使います。

## Recipe固有ファイルとデモ

`asset-manifest.json`は通常のmobile model、`asset-manifest-digging.json`は実験的worksiteを選びます。`demo-drive.json`は6輪差動Twist、`demo-trajectory.json`は4関節軌道、`demo-manual.json`は手動デモです。PS5 mappingは`ps5-controller-macos.json`で管理します。

## 実験的な掘削worksite

[手動構築の準備](../../docs/advanced/excavator/standalone.md#準備)で Model Forge まで完了し、`host-hako` 端末で実行します。Forge は移動モデルと掘削モデルの両方を生成します。`configure --digging-worksite` でバケットの衝突形状、地形、土の粒子を再生成し、Launcher が使うモデルを `excavator.soil.xml` に切り替えます。

```bash
python tools/recipe/excavator.py bucket-proxy
python tools/recipe/excavator.py configure --headless --digging-worksite
python tools/recipe/excavator.py build --headless
python tools/recipe/excavator.py doctor
```

バケットの衝突形状を変更した場合は、`bucket-proxy --viewer` で実物のメッシュと照合してから校正結果を [`bucket-collision.yaml`](bucket-collision.yaml) に記録します。`calibration.status` が `accepted` の場合に限り、`python tools/recipe/excavator.py validate-bucket` で球1個を使った衝突試験を実行できます。

[地形・粒子の設定と PS5 コントローラーでの操作](config/environment/README.md)も参照してください。土は掘削操作を試すための簡易剛体モデルです。

## ライセンス

上流MathScavator9000 assetsはBSD-3-Clauseです。再配布条件と固定revisionは[Robot Modelのライセンス情報](../../docs/license/robot-models.md)と[`LICENSE_INFO.yaml`](../../sources/models/excavator/LICENSE_INFO.yaml)を確認してください。
