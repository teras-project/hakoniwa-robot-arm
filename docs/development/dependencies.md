# 依存バージョンの確認と更新

[インストーラ](../installation/README.md)での構築に成功すると生成先に `standalone-versions.json` ができます。Robot Arm の HEAD、依存リポジトリの指定 URL と実際の SHA、モデルの取得定義、MuJoCo の版を記録します。Robot Arm 自体は現在の checkout を維持します。ローカルの未コミット変更は HEAD に含まれません。

| 対象 | 固定値や取得元の管理場所 |
| --- | --- |
| 3機種共通の Business Pack、Foundation 4部品、MuJoCo Robots、MBody Registry | [versions/standalone.json](../../versions/standalone.json) に SHA を集約。Foundation の取得元は固定した Business Pack の `catalog/foundation-components.json`、その他の Recipe 依存の取得元は各 Recipe を参照 |
| Robot Runtime | 3機種の standalone は [versions/standalone.json](../../versions/standalone.json) の `runtime` に上流 URL と SHA を共通で指定。各 Recipe の URL も照合。Nova5 の ROS 2 構成のみ [Dobot 用の固定版](../../tools/dobot/versions.json) と [fork](https://github.com/teras-project/hakoniwa-robot-runtime) を使用 |
| モデル | [sources/models](../../sources/models) の各機種の `source.yaml`。FR5 は取得時に `model-forge/fr5/source.json` を保存。取得定義の変更時や、記録のない旧環境に原本・調整済み URDF が残っている場合は[新しい生成先を使用](../../sources/models/fr5/README.md) |
| MuJoCo | 固定した MuJoCo Robots の `MUJOCO_VERSION.txt`。実行ファイルのリンク先を Ubuntu では `readelf -d`、macOS では `otool -L` で検査し、Nova5 と FR5 では `recipes/<robot>/model-forge-requirements.txt` で導入した Python 版も照合 |

`install.sh` が Recipe の実行前に固定した checkout を用意するため、手動操作と共用の Recipe や Business Pack の `plan` には `main` や `unpinned` が残ります。構築後は各 checkout と Foundation のインストール記録（`source_revision`）を検査します。OS パッケージや Python の推移的依存までは固定しません。[tools/dobot/versions.json](../../tools/dobot/versions.json) は ROS 2 の Dobot サービス用で、Nova5 のモデル取得には使いません。

Nova5 の ROS 2 構成は、仮想サービスの `configure_runtime` 拡張を使うため、[移行作業](https://github.com/teras-project/hakoniwa-robot-arm/issues/64) が完了するまで fork が必要です。構成間で切り替える場合は `HAKONIWA_ROBOT_RUNTIME_ROOT` を外し、各構成の既定の作業先を使います。旧 SHA の checkout が作業先の `sources` に残っている場合は新しい作業先を指定してください。

### 上流の最新版を試す

通常の回帰試験と分けるため、まず別の親ディレクトリに検証用の clone を作ります。次は Business Pack の例です。通常のホスト端末で Robot Arm のリポジトリから実行します。

```bash
trial=$(mktemp -d)
git clone --no-local . "$trial/hakoniwa-robot-arm"
cd "$trial/hakoniwa-robot-arm"
git ls-remote --exit-code https://github.com/hakoniwalab/hakoniwa-business-pack.git refs/heads/main
```

1. 検証用 clone の `versions/standalone.json` で `hakoniwa-business-pack` の値を表示された40桁の SHA に置き換えます。ほかの依存を試す場合も、上表の管理場所で対象だけを変更します。MuJoCo を更新する場合は Forge の Python 版も揃えます。
2. 変更を検証用ブランチにコミットし、同じコミットを各機種につき2つの空の親ディレクトリに clone します。既存の取得先や生成先を指す環境変数を外し、各 clone で[箱庭単体の手順2と3](../installation/standalone.md#2-構築して確認する)を実行します。スモークテストは同一ホストで1つずつ実行してください。
3. 同じ機種の2つの `standalone-versions.json` を `diff -u` で比較し、差分がないことを確認します。さらに同じ生成先で再インストールして、記録が変わらないことを確認します。
4. 3機種で `doctor`、動作、停止が成功した組み合わせを更新用 PR にします。更新前後の SHA と試験結果を記載し、失敗した場合は従来の固定値で再現するかを切り分けます。

[#36 の更新前の比較基準と候補 SHA](upstream-36.md)

[Dobot 仮想サービスの移行試験と上流プラグインの使い方](dobot-service-plugin.md)
