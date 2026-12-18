# GitHub Actions の検証範囲と失敗時の対応

対象は Nova5・FR5・SO-101 のシミュレーションです。GitHub Actions では Viewer や実機を操作しません。

## いつ何をテストするか

| 契機 | 対象 |
| --- | --- |
| PR | 軽量テストと変更に関係する構成・機種。実行サマリーの PR coverage に選択理由を表示 |
| main への push | 全機種の全構成と軽量テスト |
| 毎週月曜 04:17 JST（予定） | main の最新コミットで全機種の全構成と軽量テスト |
| 手動 | Actions で選んだワークフローの全機種 |

[PR ワークフロー](../.github/workflows/pull-request.yml)は PR 全体の差分を[選択処理](../tools/ci/select_tests.py)に渡します。文書のみなら重いビルドを省略します。機種固有の Recipe はその機種を全環境で、Windows 用スクリプトは Windows の全機種で検証します。複数の変更は対象を合わせ、共通ファイルや未知のパス、差分の取得に失敗した場合は全構成を選びます。選択ジョブ自体が失敗した場合は PR のチェックに失敗します。

| ワークフロー | 環境 |
| --- | --- |
| [Standalone arms](../.github/workflows/standalone.yml) | Ubuntu・macOS、軽量テスト |
| [Windows standalone arms](../.github/workflows/windows.yml) | Windows native |
| [ROS 2 Jazzy arms](../.github/workflows/ros2.yml) | Ubuntu の ROS 2 Jazzy |
| [Docker-only Jazzy arms](../.github/workflows/docker-only.yml) | Linux Docker Engine の ROS 2 Jazzy |

## 週次テストが失敗したら

1. [報告ワークフロー](../.github/workflows/weekly-failure.yml)が初回の失敗（タイムアウトを含む）で Issue を作成します。同じワークフローで複数の機種が失敗しても1件にまとめます。未解決なら次の失敗をコメントに追記します。判定に使う非表示のコメントは編集時にも残してください。
2. Issue 内の実行リンクで失敗したジョブと最初のエラーを確認します。生成できた診断ファイルの保存期間は7日です。前提準備で失敗してログがない場合はジョブの出力を確認します。
3. 通信エラーなどが疑われる場合は対象の実行画面から失敗したジョブを再実行します。コードや依存を修正した場合は新しいコミットの main 実行か手動実行で確認します。
4. 原因と成功した実行 URL を記録し、復旧を確認して Issue を閉じます。同じ実行 ID を再試行しても同じ未解決 Issue に重複投稿しません。成功時の自動クローズは行いません。

PR、push、手動実行、キャンセルは自動起票の対象外です。報告処理はテストの成否を変更しません。失敗した週次実行に対応する Issue が見つからない場合は、Actions の Report weekly test failure のログも確認してください。
