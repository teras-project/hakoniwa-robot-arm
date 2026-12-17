# FR5 source normalization

FR5のModel Forgeは、固定revisionから取得した原本と、変換に使用する正規化済みURDFを
`HAKONIWA_WORK_DIR`内で分離します。原本や正規化済みURDFをこのリポジトリへ追加しないでください。

## 正規化が必要な理由

対象の`FR5WM.urdf`には、定義がコメントアウトされている`gripper_Link`をchildとして参照する
`tool` fixed jointがあります。この参照は有効なlinkへ解決できないため、そのままではモデル変換へ
進めません。

Forge はすべての joint の parent と child を検査します。初回は、上記の未定義リンクだけが問題の場合に限り、作業コピーから該当する fixed joint を除去します。別の参照エラーがある場合は保存前に停止します。

## 手順

インストーラの `--robot fr5`、または箱庭 Workspace で次のコマンドを実行します。

```bash
python "$ARM_PACK/tools/recipe/fr5.py" forge
```

`$HAKONIWA_WORK_DIR/model-forge/fr5/` 配下に次のファイルを保持します。

- `source/fairino_description/urdf/FR5WM.urdf` は取得した原本です。
- `normalized/fairino_description/urdf/FR5WM.urdf` は変換に使用するコピーです。原本のリンクがすべて有効なら同一の内容になります。
- `install/FR5WM.contact.xml` は実行用モデルです。

手動で調整した `normalized/` のファイルがあれば上書きせず、リンクを再検査して使用します。検査エラーの場合は表示されたリンクと正規化済みファイルを確認し、修正して再実行してください。原本を編集せず、モデルや修正パッチを配布しないでください。

## 取得定義を変更する場合

`source.yaml`の取得元repository、固定revision、取得対象ファイルを変更する場合は、
新しい`HAKONIWA_WORK_DIR`を選び、原本の取得と正規化を最初から行ってください。
既存workの`source/`と`normalized/`は自動更新されません。これは、取得定義だけが新しく、
実際の変換入力は以前のrevisionという混在や、手編集した正規化結果の意図しない削除を防ぐためです。
