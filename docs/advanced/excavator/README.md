# Excavator の走行と掘削

## 走行とアームの動作を確認する

Ubuntu 24.04・macOS（Apple Silicon）では [ホストを準備](../../installation/standalone.md#1-ホストを準備する)し、`hakoniwa-robot-arm` のルートで実行します。

```bash
./install.sh --robot excavator --headless --non-interactive
./test.sh --robot excavator --smoke
```

MathScavator9000 の6輪の台車が走行・停止し、続いてアームの4関節が動きます。試験後は自動で終了します。[個別の起動・停止とログ](../../installation/standalone.md#mathscavator9000-の移動モデル)も参照してください。移動モデルの Viewer 表示は未確認です。

Windows native では [PowerShell で手動構築](windows.md#準備)します。WSL2 や、構築工程を個別に確認したい場合は [macOS・Ubuntu・WSL2 の手動手順](standalone.md#準備)を使います。

## 掘削を試す

README の GIF は実験的な掘削環境です。標準デモは移動モデル `excavator.mobile.xml` を使います。`install.sh` に `--environment yes` を付けても掘削には切り替わりません。

[手動構築の準備](standalone.md#準備)を Model Forge まで進め、[専用 Recipe の掘削設定](../../../recipes/excavator/README.md#実験的な掘削worksite)で `configure --digging-worksite` を指定します。地形と土の粒子を含む `excavator.soil.xml` を使います。走行試験では掘削の成否を判定しません。

[Recipe の確認状況](../../../recipes/excavator/README.md#確認状況) · [応用構成](../README.md)
