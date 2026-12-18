# Ubuntu・macOS の手動構築でホストを準備する

このページは [Nova5 の手動構築](README.md#手動構築)に共通の準備です。SO-101 の把持デモでは手順3までを使います。通常の [インストーラ](../installation/README.md)を使う場合は不要です。

## 1. ホストの前提を準備する

[Ubuntu](../installation/standalone.md#ubuntu-2404) または [macOS](../installation/standalone.md#macosapple-silicon) の OS パッケージを準備します。インストーラ用の「共通の手順」に進む前にこのページに戻り、通常のホスト端末でツールを確認します。

```bash
python3.12 --version
cmake --version
```

両方のバージョンを確認したら、[手動構築用の2リポジトリを取得](manual-build.md#cloneと依存リポジトリ)します。準備済みならその親ディレクトリから始めます。

```bash
cd hakoniwa-robot-arm
```

## 2. `host-hako`端末を開く

| 項目 | 内容 |
| --- | --- |
| 実行端末 | 通常のHost terminal。この操作後に開くchild shellが`host-hako`になる。 |
| 実行ディレクトリ | cloneした`hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 前段で確認済みのHostコマンドと、clone済みの2リポジトリ |
| この作業のゴール | Foundation、Forge、Runtimeの操作に使用する`host-hako`端末が開く。 |

通常のHost terminalで`hakoniwa-robot-arm`のrepository rootへ移動し、`pwd`で確認してください。次のコマンドだけを実行し、新しいプロンプトを待ちます。

実行するコマンド（通常のHost terminal）:
```bash
source profiles/tool-env/enter-host-hako.bash
```

新しく開いた`host-hako` shellで確認します。

実行するコマンド（`host-hako`）:
```bash
pwd
```

promptが`(host-hako) (hako)`で始まり、`pwd`の結果が`.../hakoniwa-business-pack`ならOKです。

## 3. FoundationとRuntime Recipeを準備する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`のrepository root |
| この作業の入力成果物 | clone済みリポジトリと、前段で確認済みのHostコマンド |
| この作業のゴール | FoundationとNova5 Runtime Recipeの依存が兄弟の`work-host`へ準備され、両方のdoctorが成功する。 |

`plan`はファイルを変更せず、Recipeを解決できることを事前確認します。基本手順では内容を利用者が判断する必要はなく、コマンドの成否だけを確認します。

実行するコマンド（`host-hako`、`hakoniwa-business-pack`リポジトリルート）:
```bash
python3.12 tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml
```

先頭に`Recipe plan:`が表示され、`error:`で終了しなければOKです。

実行するコマンド（`host-hako`、`hakoniwa-business-pack`リポジトリルート）:
```bash
python3.12 tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml

python tools/workspace.py doctor
python tools/recipe.py doctor \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-joint-trajectory-control.yaml
```

doctorに次のような`[OK]`と`SATISFIED`が表示されれば正常です。

```text
[OK] Foundation Python and Hakoniwa modules are workspace-owned.
Foundation: SATISFIED
[SATISFIED] Recipe dependency ...
[SATISFIED] Recipe runtime: ...
```

両方の doctor に `[NG]`、`MISSING`、`error:` がなければ成功です。初回の plan では構築前の成果物が `MISSING` でも構いません。

ここまでの手順は Nova5 の Recipe で Foundation を用意しています。**SO-101 の場合**はここで [把持デモの手順1](../examples/so101-grasp.md#1-so-101のモデルを生成する)へ戻ってください。

## 4. Model Forge Recipeを準備する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-business-pack`のrepository root |
| この作業の入力成果物 | Nova5 Model Forge Recipeと、前段で準備したFoundation |
| この作業のゴール | 上流モデルの取得とMJCF変換に必要なツール、Python packageを準備する。 |

Forge Recipeを解決し、変換に必要なツールとPython packageを準備します。

実行するコマンド（`host-hako`、`hakoniwa-business-pack`リポジトリルート）:
```bash
python tools/recipe.py plan \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-model-forge.yaml

python tools/recipe.py configure \
  --recipe ../hakoniwa-robot-arm/recipes/nova5/nova5-model-forge.yaml
```

`plan`の先頭に`Recipe plan:`が表示され、両コマンドが`error:`で終了しなければOKです。

## 5. 上流モデルからNova5 MJCFを生成する

| 項目 | 内容 |
| --- | --- |
| 実行端末 | `host-hako` |
| 実行ディレクトリ | `hakoniwa-robot-arm`のrepository root |
| この作業の入力成果物 | 固定revisionで指定された上流Nova5 Xacro／STL mesh、`actuator.yaml`、`contact-excludes.yaml`、前段で準備したForge変換ツール |
| この作業のゴール | 上流のURDF/XacroモデルをMuJoCo形式のMJCFへ変換し、`../work-host/model-forge/nova5/install/nova5.contact.xml`を生成する。 |

`host-hako`でRobot Arm repositoryへ移動して実行します。

実行するコマンド（`host-hako`、Robot Arm repository rootへ移動する）:
```bash
cd ../hakoniwa-robot-arm
python tools/recipe/nova5.py forge
ls -l ../work-host/model-forge/nova5/install/nova5.contact.xml
```

Forgeログに`Nova5 output`と`.../work-host/model-forge/nova5/install/nova5.contact.xml`が表示され、最後の`ls`で同じファイルを確認できればOKです。`No such file or directory`ならNGです。変換内容は[Nova5 Model Forge](../reference/model-forge.md)を参照してください。

この端末は開いたまま、[箱庭単体](standalone.md#ビルド)、[ROS 2 Jazzy](ros2.md#ビルド)、[Host + Docker](../advanced/host-docker/macos-linux.md#準備) または [DualSense](../examples/gamepad.md#準備) の手順に戻ります。
