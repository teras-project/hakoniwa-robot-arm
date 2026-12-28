# GitHub Actions の検証範囲と失敗時の対応

GitHub Actions で実行する結合試験は構成ごとに対象機種が異なります。[利用できる構成](../reference/robots.md)のうち、以下の範囲を画面なしで試験します。Viewer とロボット実機は操作しません。

| ワークフロー | 実行環境 | 結合試験の対象 |
| --- | --- | --- |
| [Standalone arms](../../.github/workflows/standalone.yml) | Ubuntu 24.04・macOS 15（Apple Silicon） | Nova5・FR5・SO-101・iiwa 14・Excavator（移動モデル） |
| [Windows standalone arms](../../.github/workflows/windows.yml) | Windows native | Nova5・FR5・SO-101 |
| [ROS 2 host arms](../../.github/workflows/ros2.yml) | Ubuntu 22.04／Humble・Ubuntu 24.04／Jazzy | Nova5・FR5・SO-101 |
| [Docker Jazzy arms](../../.github/workflows/docker-only.yml) | Ubuntu の Docker Engine で Docker-only と Host + Docker | Nova5・FR5・SO-101 |

単体構成での DualSense 入力再生と自動デモへの復帰は Nova5・FR5・SO-101 が対象です。実際のパッド接続、[SO-101 のキューブ把持](../examples/so101-grasp.md)、[実験的な掘削](../advanced/excavator/README.md)は確認しません。iiwa 14 は[モデル変換ツールの軽量テスト](../../tools/tests/test_iiwa14_forge_tools.py)7件に加え、モデルの取得と生成、7関節の動作、停止、静止時の力覚を試験します。

## いつ何をテストするか

| 契機 | 対象 |
| --- | --- |
| PR | 軽量テストと変更に関係する構成・機種。実行サマリーの PR coverage に選択理由を表示 |
| main への push | [Main smoke tests](../../.github/workflows/main-smoke.yml) で軽量テストと Nova5 の Ubuntu 24.04 standalone・ROS 2 Jazzy |
| 毎週月曜 04:17 JST（予定） | main の最新コミットで上表の全組み合わせと軽量テスト |
| 手動 | Weekly tests で上表の全組み合わせ、または選んだワークフローの対象機種 |

[PR ワークフロー](../../.github/workflows/pull-request.yml)は PR 全体の差分を[選択処理](../../tools/ci/select_tests.py)に渡します。README や `docs/` の Markdown のみなら軽量テストを実行し、結合試験を省略します。例外として、ROS パッケージに含める `ros2_packages/hakoniwa_dobot/README.md` の削除時には関連ビルドも実行します。

- Nova5・FR5・SO-101 の Recipe 変更はその機種を上表の各構成で試験します。Excavator・iiwa 14 の Recipe やモデル定義の変更は、該当機種の単体構成だけです。
- `run.sh` のみなら Nova5 の単体構成と ROS 2、`install.ps1` なら Windows の3機種を試験します。
- `tools/desktop.py` は Docker の3機種と Windows の Nova5、`desktop.ps1` は Docker と Windows の Nova5 を選びます。

複数の変更は選択結果を合わせます。共通ファイルや未分類のパスがある場合、差分を取得できない場合は上表の全組み合わせを選びます。選択ジョブ自体が失敗した場合は PR のチェックに失敗します。

PR に `full-ci` ラベルを付けると、文書のみの変更でも上表の全組み合わせを実行します。ラベル追加時に選択を再実行し、外した場合は次の push から通常の差分判定に戻ります。

## PR・週次テストの結果と macOS の再試行

PR テストと Weekly tests が終わると、[Test summary](../../.github/workflows/pr-test-summary.yml) が試行ごとに結果と元の実行へのリンクを Actions に残します。PR 本体のチェック数は変わりません。サマリーの緑色は集計の完了を示します。マージの判断には PR 本体のチェック結果を使います。

失敗の原因がすべて macOS arm64 ランナー不足で、該当ジョブのステップが一つも開始されていない場合に限り、失敗ジョブをまとめて再実行します。初回を含め3回までで、手動再実行も回数に含みます。テスト失敗が混在する場合、手動キャンセル、承認待ち、更新済みの PR、古い実行は対象外です。ランナー不足が続く場合は、時間を置いて手動で失敗ジョブを再実行してください。

サマリーは既定ブランチ上のスクリプトと GitHub API のメタデータだけを使用します。fork の変更や成果物を読み込んで実行しません。

## ビルドキャッシュと実行時間の確認

週次は前回のキャッシュを復元せず、空の作業先から構築します。ジョブ内の再インストールでは初回の成果物を利用できます。次の PR に向けて週次で作ったコンパイル結果も保存します。PR の ccache キーにはコミットごとの SHA の代わりに `versions/standalone.json` のハッシュを使います。復元後は ccache がコンパイラと入力を照合します。

Nova5 選択時は `Shared Windows build and arm switching` が独立して Nova5 → FR5 → Nova5 の再利用・動作・起動中の保護を確認します。通常構築や Linux の入力生成を待ちません。

Nova5 が対象のときだけ[親ワークフロー](../../.github/workflows/windows.yml)で Linux の RPC 入力を1回生成します。Windows は[機種ごと](../../.github/workflows/windows-arm.yml)にジョブを分け、Nova5 も Linux の RPC 入力生成と並行して通常構築・動作試験を始めます。RPC 結合直前に同じ実行の生成ジョブの成功を最長30分待ち、成果物を取得します。生成に失敗したら失敗ジョブをまとめて再実行してください。Windows 単独の再試行では同じ実行の成功済み成果物を使います。保存期限（7日）を過ぎたら全ジョブを再実行します。vcpkg のバイナリは runner イメージの版をキーにし、復元したパッケージの再利用可否は vcpkg が ABI で判定します。`Prepare Boost and GLFW` の復元件数と時間を確認してください。

Docker は選択された機種ごとに `docker-only` と `host-docker` を別の Ubuntu runner で並列実行します。構成ごとに ccache と診断ファイルを分けます。ホスト側は4並列でビルドし、`Build the native host` で始まるステップの末尾に統計を出します。ジョブの実行時間は Actions の各ステップで確認できます。

週次以外の ROS 2 ホスト試験では、ディストリビューション・CPU・機種ごとに ccache のコンパイル結果を復元します。初回ビルドが途中で失敗した場合も、その時点までの結果を保存します。作業先と ROS 用 venv はジョブごとに構築し、今回のコンパイルのヒット数とミス数を `ccache.log` に記録します。CI でのネイティブビルドは `CMAKE_BUILD_PARALLEL_LEVEL=4` を使います。

Windows の通常・共有ビルドでは Visual Studio Generator を維持し、vcpkg の準備後に MSBuild の `UseMultiToolTask` を有効にします。コンパイラのプロセス数をプロジェクト間で調整し、上限を論理 CPU 数と CMake 並列数の小さい方に合わせます。

Linux での RPC 入力生成と Host-Docker 試験では `HAKONIWA_DESKTOP_BUILD_JOBS=4` を指定し、Jazzy コンテナの構築時だけ CMake と Make に並列数を渡します。未指定ならイメージ既定の2並列です。Docker-only は初回構築後の `container-ccache.log` とステップのログでヒット率を確認できます。vcpkg と Docker-only は同じ保存先を使っていた旧キーも復元候補に含めます。

## 週次テストが失敗したら

[週次テスト](../../.github/workflows/weekly.yml)の定期実行では、失敗原因が macOS ランナー不足だけなら、最新の週次実行と既定ブランチの先頭が一致することを確認して再試行します。再試行で成功した場合は起票しません。上限に達した場合や再試行を依頼できなかった場合は、その理由も報告します。手動で開始した Weekly tests では結果の集計だけを行います。

1. テストの失敗やタイムアウトは初回から Issue で報告します。複数の環境・機種が失敗しても1件にまとめます。未解決なら次の失敗をコメントに追記します。判定に使う非表示のコメントは編集時にも残してください。
2. Issue 内の実行リンクで失敗したジョブと最初のエラーを確認します。生成できた診断ファイルの保存期間は7日です。前提準備で失敗してログがない場合はジョブの出力を確認します。
3. 通信エラーなどが疑われる場合は対象の実行画面から失敗したジョブを再実行します。コードや依存を修正した場合は新しいコミットの main 実行か手動実行で確認します。
4. 原因と成功した実行 URL を記録し、復旧を確認して Issue を閉じます。同じ実行 ID を再試行しても同じ未解決 Issue に重複投稿しません。成功時の自動クローズは行いません。

PR、push、手動実行、キャンセルは自動起票の対象外です。報告処理はテストの成否を変更しません。失敗した週次実行に対応する Issue が見つからない場合は、Actions の Test summary の weekly ジョブのログも確認してください。

## 開発時の軽量テスト

Ubuntu 24.04 で次を実行すると、[GitHub Actions](../../.github/workflows/standalone.yml) の `lightweight` ジョブと同じテストを再現できます。

```bash
sudo apt install -y git ruby cmake python3.12 python3-pytest python3-yaml python3-markdown-it
./tools/tests/run_lightweight.sh
```

対象は CI のテスト選択・週次報告、インストーラ、起動・停止コマンド、Recipe と関節設定、FR5 の正規化、SO-101 のモデル検査、iiwa 14 のモデル変換、動作と停止の判定、CMake 設定、ROS 2 と Dobot のオフラインテストです。対象ファイルは [実行スクリプト](../../tools/tests/run_lightweight.sh) に列挙し、スキップ時は理由を表示します。Foundation、取得済みモデル、ROS 2 の実行環境、実機は不要です。

### 文書のリンクと索引を確認する

軽量テストには[文書の検査](../../tools/tests/test_ci_docs.py)も含まれます。Git で管理する Markdown のリンクと画像を検査し、リンク先が Markdown の場合は見出しや HTML のアンカーも確認します。外部 URL には接続しません。

新しい文書や画像は `git add` で登録し、`docs/` 内の Markdown は[総合索引](../README.md)から同じ `docs/` 内のリンクをたどって開けるようにしてください。リポジトリのルートで文書だけを検査できます。

```bash
python3.12 -m pytest -q tools/tests/test_ci_docs.py
```

| 表示 | 確認すること |
| --- | --- |
| `missing target` | ファイル名の大文字・小文字、相対パス、Git への追加漏れ |
| `missing anchor` | 見出しの変更や同名の見出しに付く連番 |
| `unreachable` | 総合索引または関連するガイドから新しい文書へのリンクがあるか |

## 箱庭単体の GitHub Actions と失敗時の調査

PR では軽量テストと影響先を選択し、`main` では Ubuntu の Nova5、週次実行では Ubuntu 24.04 および macOS 15（Apple Silicon、arm64）で単体構成に対応する5機種を検証します。OS と機種ごとに専用の runner を割り当て、空の作業領域から4並列でビルドします。失敗した場合も他の試験は続行します。各ジョブの `Record host tools and resolved revisions` に OS と CPU の情報を記録します。macOS では `sw_vers` と `sysctl` の出力でバージョンと CPU 名を確認できます。

PR と `main` では C/C++ のコンパイル結果を OS、CPU アーキテクチャ、機種ごとに ccache で再利用します。兄弟リポジトリ、Foundation のインストール先、モデル、CMake のビルドディレクトリは毎回作り直します。GitHub Actions の `Restore compiler cache` で復元の成否を、`Report ccache statistics` の `Hits` と `Misses` で今回のコンパイル結果の再利用状況を確認できます。

SO-101 と iiwa 14 は通常構成で Sensor Adapter が取得されていないことを確認してから、Ubuntu・macOS で [`--sensors --headless` のビルドと受信試験](sensors.md)を行います。

キャッシュを使わずに検証する場合は、Actions → Standalone arms → Run workflow で `use_ccache` をオフのまま実行します。オンにすると PR と同じ設定になります。

`Install from scratch` のログで初回の `standalone-versions.json` を確認できます。`Repeat the same installation` では再インストール後の記録との差分を検査します。同じ試験をローカルで行うには、機種ごとに新しい親ディレクトリを用意して[箱庭単体の手順1](../installation/standalone.md#1-ホストを準備する)から始め、手順2の画面なしのインストールを同じ引数で2回実行してから手順3に進みます。CI はその後に `run.sh` で起動・状態確認・停止も行います。

Ubuntu では Nova5 のビルドで共通アプリの RPC 設定テスト5件を実行します。SO-101 では通常デモに続き、[プラグインと共有メモリを使った実通信試験](rpc-services.md)で関節の移動と停止を確認します。

失敗した場合はジョブの最初のエラーと `standalone-<os>-<robot>-diagnostics` を確認してください。保存期間は7日です。

| ファイル | 調べる内容 |
| --- | --- |
| `versions.log` | ホストのツールと取得したリポジトリのコミット |
| `standalone-versions.json` | 初回構築が成功したときの依存リポジトリ、モデルの取得定義、MuJoCo の版 |
| `ccache.log` | ccache を有効にしたジョブのヒット数とミス数 |
| `check.log`、`install.log`、`reinstall.log` | ホストの不足パッケージ、取得、Forge、ビルド、再実行時のエラー |
| `sensor-install.log`、`sensor-smoke.log` | SO-101 と iiwa 14 のセンサービルド、受信時刻と測定値、終了確認 |
| `servoj.log` | Ubuntu の SO-101 で使った Runtime と MuJoCo の版、RPC の応答と関節角 |
| `smoke.log`、Plant と送信プロセスの標準出力・標準エラー | 起動状態、軌道送信、JointState と終了確認 |

ログは実行した工程のものだけが残ります。モデル、変換結果、認証情報を含むセッションファイルは収集対象から外しています。
