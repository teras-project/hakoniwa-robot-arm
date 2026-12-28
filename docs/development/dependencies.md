# 依存バージョンの確認と更新

[インストーラ](../installation/README.md)での構築に成功すると生成先に `standalone-versions.json` ができます。Robot Arm の HEAD、依存リポジトリの指定 URL と実際の SHA、モデルの取得定義、MuJoCo の版を記録します。Robot Arm 自体は現在の checkout を維持します。ローカルの未コミット変更は HEAD に含まれません。

| 対象 | 固定値や取得元の管理場所 |
| --- | --- |
| 単体構成の5機種で使う Business Pack、Foundation 4部品、MuJoCo Robots、MBody Registry | [versions/standalone.json](../../versions/standalone.json) に SHA を集約。Foundation の取得元は固定した Business Pack の `catalog/foundation-components.json`、その他の Recipe 依存の取得元は各 Recipe を参照 |
| Robot Runtime | [versions/standalone.json](../../versions/standalone.json) の `runtime` に上流 URL と SHA を集約。5機種の単体構成と Nova5・FR5・SO-101 の ROS 2 構成で同じ版を使い、各 Recipe の URL も照合 |
| Sensor Adapter | [versions/standalone.json](../../versions/standalone.json) の `sensors` で固定。`--sensors` を選択した SO-101 と iiwa 14 で使用 |
| モデル | [sources/models](../../sources/models) の各機種の `source.yaml`。FR5 は取得時に `model-forge/fr5/source.json` を保存。取得定義の変更時や、記録のない旧環境に原本・調整済み URDF が残っている場合は[新しい生成先を使用](../../sources/models/fr5/README.md) |
| MuJoCo | 固定した MuJoCo Robots の `MUJOCO_VERSION.txt`。実行ファイルのリンク先を Ubuntu では `readelf -d`、macOS では `otool -L` で検査し、Nova5 と FR5 では `recipes/<robot>/model-forge-requirements.txt` で導入した Python 版も照合 |

`install.sh` が Recipe の実行前に固定した checkout を用意するため、手動操作と共用の Recipe や Business Pack の `plan` には `main` や `unpinned` が残ります。構築後は各 checkout と Foundation のインストール記録（`source_revision`）を検査します。OS パッケージや Python の推移的依存までは固定しません。[tools/dobot/versions.json](../../tools/dobot/versions.json) は ROS 2 の Dobot サービス用で、Nova5 のモデル取得には使いません。

Foundation の4部品は Nova5・FR5・SO-101・Excavator・iiwa 14 の `*-joint-trajectory-control.yaml` の `foundation_requirements.<部品>.source.revision` にも同じ SHA を指定します。週次更新では JSON と5つの Recipe を一緒に更新します。手動で版を試す際も6ファイルを揃えてください。インストーラは取得前に不一致を検出し、Business Pack は導入記録と照合します。単独で Recipe を実行する場合は [#304](https://github.com/hakoniwalab/hakoniwa-business-pack/pull/304) を含む版を使用してください。手動の configure ではクリーンな兄弟 checkout が切り替わることがあるため、別の版も使用する場合は取得先を分けます。

### Foundation の取得先と更新候補の照合

[インストーラ](../../tools/standalone.py)はまず Business Pack の取得先を決め、その隣を Foundation の取得先の候補にします。Foundation の1部品でも版や作業状態が異なるか、分離先に既存の部品があれば、4部品をまとめて作業先の `sources/<機種>` に分けます。Foundation の相違だけで Business Pack の取得先は変わりません。取得先を指定する場合は既存ディレクトリの絶対パスを `HAKONIWA_FOUNDATION_SOURCE_ROOT` に設定し、`--inherit-env` を使います。指定先の既存 checkout も固定版と一致する必要があります。

固定版の Business Pack で候補を照合するには、リポジトリ直下から次を実行します（Bash、Ruby、Python、Git が必要です）。`HAKONIWA_COMPOSER` には検証済みの Business Pack のパスを指定してください。

```bash
for arm in nova5 fr5 so101 excavator; do
  python3 "${HAKONIWA_COMPOSER:?}/tools/recipe.py" outdated \
    --recipe "recipes/$arm/$arm-joint-trajectory-control.yaml" \
    --track foundation/hakoniwa-core-pro=main \
    --track foundation/hakoniwa-pdu-endpoint=main \
    --track foundation/hakoniwa-pdu-bridge-core=main \
    --track foundation/hakoniwa-pdu-python=main || exit 1
done
```

各機種の `current_sha` を `versions/standalone.json` と、`candidate_sha` を週次処理の候補と照合します。書き込み権限を持つ週次処理では外部コードを実行せず、GitHub API で SHA を取得します。

旧版から更新するときは `HAKONIWA_ROBOT_RUNTIME_ROOT` の指定を確認してください。旧 SHA の checkout が作業先の `sources` に残っている場合は新しい作業先を指定します。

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
4. 更新対象の機種で `doctor`、動作、停止が成功した組み合わせを更新用 PR にします。更新前後の SHA と試験結果を記載し、失敗した場合は従来の固定値で再現するかを切り分けます。

[#36 の更新前の比較基準と候補 SHA](upstream-36.md)

[Dobot 仮想サービスの移行試験と上流プラグインの使い方](dobot-service-plugin.md)

## 週次の更新 PR

通常のインストールは引き続き固定 SHA を使います。更新処理ごとに対象が異なります。Foundation は上記の5機種、モデルの追跡と Dependabot の Python 更新は Nova5・FR5・SO-101 が対象です。iiwa 14 のモデルと Sensor Adapter は手動で更新します。

- [Dependabot](../../.github/dependabot.yml) が火曜に GitHub Actions と Forge の Python パッケージを別グループで調べます。`mujoco-core` は除外します。手動確認は Insights → Dependency graph → Dependabot で対象の Check for updates を実行します。個別の保留は `ignore` に追加します。
- [Propose asset updates](../../.github/workflows/update-assets.yml) が火曜 03:23 UTC に箱庭やモデルを調べます。Actions → Propose asset updates → Run workflow で main を選びます。既定では概要の表示だけです。Only show candidates を外すと差分のあるグループごとに PR を作成または更新します。
- 独自の JSON と YAML には Git SHA のほかに同期条件があります。Renovate の Custom Manager で SHA を抽出しても、候補コミットの MUJOCO_VERSION.txt を読んで別のパッケージの版を決める処理が必要なので、ここは[専用スクリプト](../../tools/ci/update_assets.py)で管理します。

| グループ | 追跡対象 |
| --- | --- |
| foundation、runtime、simulation | それぞれ Business Pack と Foundation、Robot Runtime、MuJoCo Robots と MBody Registry の main。simulation で Nova5 と FR5 の Python MuJoCo も同期 |
| ros、dobot | PDU 関連は main、Dobot のメッセージとデモは jazzy |
| model-nova5、model-fr5、model-so101 | source.yaml の branch を追跡し LICENSE_INFO.yaml も更新。[FR5WM の保留理由](upstream-36.md)を参照 |

Excavator の[掘削用パッケージ](../../recipes/excavator/bucket-proxy-requirements.txt)は `simulation` の同期対象外です。MuJoCo を更新する際は別途確認してください。

ローカルではリポジトリ直下で GitHub CLI にログイン済みの状態から `python3 -I tools/ci/update_assets.py simulation` で比較できます。`--write /tmp/body.md` を付けると差分がある場合に作業ツリーを書き換え、PR 本文を出力します。上流のコードはこの工程では実行しません。

### Foundation の検証

週次・手動ともに、読み取り専用の `verify-foundation` ジョブで [Business Pack の固定版](https://github.com/hakoniwalab/hakoniwa-business-pack/tree/c74122e83d107c7061deedca59887e790ccfd95a) を使います。編集ツールの版はワークフロー内で管理し、更新候補の Business Pack は実行しません。ツールを更新する際は `ref` の変更を別途レビューしてください。

1. [検証スクリプト](../../tools/ci/verify_foundation.py) が Nova5、FR5、SO-101、Excavator、iiwa 14 の Recipe を一時領域にコピーし、変更する各コンポーネントに対して `recipe.py update-revision` を実行します。
2. 編集結果と自動更新の提案を比較し、`recipe.py outdated` で保留中のものも含めた全 Foundation の固定値を `versions/standalone.json` と照合します。
3. 公開ジョブには検証した6ファイルの SHA-256 だけを渡します。公開ジョブが独立に計算した内容と一致する場合にだけ Foundation の PR を作成・更新できます。途中で上流の main が進んだ場合はワークフローを再実行します。検証に失敗しても他のグループは処理を継続します。

### 権限とレビュー

- 標準の GITHUB_TOKEN では Settings → Actions → General で GitHub Actions の PR 作成を許可する必要があります。ジョブの書き込み権限は Contents と Pull requests です。組織で許可する Actions を制限している場合は peter-evans/create-pull-request の利用可否も確認します。
- 標準トークンの PR では CI の実行に承認が必要になる場合があります。Checks に [Pull request tests](../../.github/workflows/pull-request.yml) が現れない場合や無人で起動する場合は、このリポジトリだけに上記2権限を持つ fine-grained token を Actions secret の `ASSET_PR_TOKEN` に登録し、再実行して更新します。既存 PR に新規コミットが発生しない場合は開き直して CI を確認します。
- PR の Files changed、上流比較リンク、Checks で対象機種の結果を確認します。失敗した PR は残し、自動マージしません。モデルでは取得対象とライセンスを人手でも確認します。標準の Dependabot PR も同様に確認します。
- `deps/assets-*` は自動更新専用です。手修正は別ブランチで行います。停止するときはスクリプトの `HOLDS` にグループ名または `owner/repo` と理由を追加します。既存 PR は必要に応じて閉じます。保留を解除すると次回から比較が再開します。
