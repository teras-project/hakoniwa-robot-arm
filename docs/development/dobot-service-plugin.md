# Dobot 仮想サービスの移行試験（#62）

上流 Runtime の [d94af22e](https://github.com/hakoniwalab/hakoniwa-robot-runtime/tree/d94af22ef81b8dae52b8094518146673a6846d06) で、1台のロボットが複数のサービスを処理する方式を検証しました。MovJ は指令を受理したステップで応答し、実際の動作は `ServoModel` が継続します。同じサービスの次の要求は前の応答後に受け付けます。

## 再現手順

Linux で Robot Arm のルートから実行します。隣の Runtime は [standalone の固定版](../../versions/standalone.json) に合わせます。別の場所にある場合は `HAKONIWA_ROBOT_RUNTIME_ROOT` を指定してください。

```bash
rt=${HAKONIWA_ROBOT_RUNTIME_ROOT:-../hakoniwa-robot-runtime}
out=$(mktemp -d)
g++ -std=c++20 -I. -I"$rt/include" -I"$rt/src" \
  tools/dobot/test/service_plugin_probe.cpp \
  "$rt/src/plugin/plugin_library.cpp" \
  "$rt/src/runtime/service/async_service_pipeline.cpp" \
  "$rt/src/runtime/service/service_plugin_adapter.cpp" \
  -ldl -o "$out/probe" && "$out/probe"
```

[試験コード](../../tools/dobot/test/service_plugin_probe.cpp) は上流の組み込みプラグイン読み込み、要求取得、制御、応答生成を通します。通信は1バイトの試験メッセージを使うメモリ上のサーバー、物理モデルは指令位置をそのまま返す6軸の模擬モデルです。実機、ROS 2、共有メモリは使用しません。

| 試験 | 確認結果 |
| --- | --- |
| MovJ の連続要求 | 第1軸 30° の受理直後に応答。移動途中に受理した 0° の指令も応答し、30° 到達後に戻る |
| GetAngle | 2件目の MovJ と同じステップで処理し、制御後の 15° を返す |
| Stop | 15° で停止し、待機中の指令も破棄して位置を保持 |
| キャンセル | 試験専用の保留要求を取り消し、Canceled 応答後に同じサービスで再受付 |

## 試験で確認したプラグインの役割

| fork での役割 | 上流での対応 |
| --- | --- |
| `configure_runtime` で制御器を置き換える | Dobot 用 Manifest にロボット単位のプラグインを登録。サービス用ビルドで `HAKO_ROBOT_ARM_CONTROLLER_PLUGIN` を有効化し、6軸の順序と名前を検査する |
| `NonLockstepRequestQueue` で要求を受け渡す | サービスごとの `AsyncServiceCommandSource` から `on_request` で内容をコピーし、`on_step` で一度だけ実行。動作待ち行列は ServoModel に残す |
| `IRequestPublisher` で応答する | `AsyncServiceResponsePublisher` がサービスごとに `on_response` を呼ぶ。Core が用意した応答ヘッダーを維持し、実測値は物理更新後に読む |

[上流の実装](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/d94af22ef81b8dae52b8094518146673a6846d06/src/runtime/service/async_service_pipeline.cpp) は同じサービスで応答待ちの間に次の要求が届くとエラーにします。受理済みの動作を中断するには Stop を使います。未完了の RPC のキャンセルとは区別します。

## TCP 版での採用方法

上流の ManifestFactory はサービスの通信に Core の共有メモリを使います。別ホストや Docker からも利用できるように、[Dobot の実行ファイル](../../apps/dobot/main.cpp) は同じ上流 Runtime の `RobotServiceComponents` に TCP 用の入力、制御器、応答処理を登録します。この構成では外部プラグインをロードしません。

- `DobotRpcChannel` は受信スレッドとシミュレーションの間に最大64件の要求を保持します。リセットとキャンセルにも同じロックを使い、ネットワークへの送信中はロックを解放します。
- `DobotRpcSource` は1ステップに1件を処理し、要求を連番で管理します。手動・軌道制御は登録せず、関節ごとの直接指令も購読しません。MovJ を受理した後は ServoModel が指令を順番に実行します。
- `DobotRpcPublisher` は物理更新後の `IStatePublisher` です。完了したステップで Dobot の制御が選択されたことを確認し、元の TCP 要求に応答します。GetAngle は更新後の実測値を返します。

実際の通信と物理モデルは [ROS 2 のインストールと試験](../installation/ros2.md)で確認します。

## TCP と Core 共有メモリの接続試験（#83）

[Runtime #90](https://github.com/hakoniwalab/hakoniwa-robot-runtime/issues/90#issuecomment-7861047352) の提案に沿い、Linux の隔離した環境で、Python の型付きクライアントから TCP、`rpc-bridge`、Core 共有メモリを通して Dobot の要求を送りました。受信側は Core のポーリング API を使った試験用サーバーです。上のプラグイン単体試験とは別に実施しました。

### 上流版で確認した制約

- Core `2cedb9e6`、Endpoint `17b93267`、[PDU-RPC `f8dc75ab`](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/tree/f8dc75abe264703439d8dd51ef909ab323903a1f) を使い、`HAKO_PDU_RPC_ENABLE_SHM=ON` でビルドしました。
- Python が生成した `RobotMode` 要求はメタデータ24、ヘッダー268、本文1の計293バイトです。ブリッジは整列済みの作業領域と同じ296バイト以上を要求し、SHM に転送する前に status 4、result 1 を返しました。診断用に304バイトまで末尾を埋めると3回とも成功しました。
- [PDU-RPC #95](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/issues/95) の検証では、作業領域はそのままに、入力の最小長だけを `base_off + sizeof(WireHeader)` に変えました。以下はこのローカル修正を用いた結果です。Robot Arm の固定依存にこの修正は含まれません。
- ROS 用の TCP 多重化設定には通常のエンドポイントが要求する `role` がありません。`role: server` を追加して複数クライアントで試すと、応答がタイムアウトすることがありました。

### 試験条件と観測結果

1. 生成済みの Dobot 定義から `RobotMode`、`MovJ`、`GetAngle`、`Stop` を選び、各経路に専用のループバック TCP ポートを割り当てます。1個の `RpcClient` で4サービスを共有し、各サービスに同一のクライアント名を指定します。
2. ブリッジのノード `dobot_virtual` に TCP サーバーとサービス別の SHM クライアントを定義します。全 SHM 経路で同じアセット名、Core 設定、1,000 µs の刻みを使います。Conductor、試験サーバー、ブリッジを起動し、アセット登録後に `hako-cmd start` を実行します。
3. サーバーは有効化した `ServoModel` に直前の指令位置を観測値として戻します。生成した C++ パケットで要求を読み、モードと第1軸の角度（度）を文字列で返します。角度は試験用の単一値です。
4. 第1軸に55°の `MovJ` を送り、応答後にモード7と途中の角度を確認します。`Stop` 後の角度は100 ms 後も同値でした（例 5.88°）。モード5に戻り、続く0°の指令も完了しました。型付きクライアントの要求 ID 照合も通過しました。
5. 全接続を閉じ、同じサーバーに再接続して同じ試験を繰り返しました。プロセス一式を再起動して再試行し、合計4周が成功しました。別試験では `RobotMode` の応答を保留して Future をキャンセルし、サーバーでの取消受信とクライアントでの取消完了を確認しました。

ROS 2 ノード、Manifest 経由の Service Plugin、MuJoCo をつないだ試験と、動作中の切断・再起動は残っています。共有ポートでの多重化と併せて確認するまで、既存の TCP 版を維持します。
