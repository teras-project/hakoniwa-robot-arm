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
- [PDU-RPC #95](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/issues/95) の検証では、作業領域はそのままに、入力の最小長だけを `base_off + sizeof(WireHeader)` に変えました。以下はこのローカル修正を用いた結果です。マージ版での試験は次節に記録しました。
- ROS 用の TCP 多重化設定には通常のエンドポイントが要求する `role` がありません。`role: server` を追加して複数クライアントで試すと、応答がタイムアウトすることがありました。

### 試験条件と観測結果

1. 生成済みの Dobot 定義から `RobotMode`、`MovJ`、`GetAngle`、`Stop` を選び、各経路に専用のループバック TCP ポートを割り当てます。1個の `RpcClient` で4サービスを共有し、各サービスに同一のクライアント名を指定します。
2. ブリッジのノード `dobot_virtual` に TCP サーバーとサービス別の SHM クライアントを定義します。全 SHM 経路で同じアセット名、Core 設定、1,000 µs の刻みを使います。Conductor、試験サーバー、ブリッジを起動し、アセット登録後に `hako-cmd start` を実行します。
3. サーバーは有効化した `ServoModel` に直前の指令位置を観測値として戻します。生成した C++ パケットで要求を読み、モードと第1軸の角度（度）を文字列で返します。角度は試験用の単一値です。
4. 第1軸に55°の `MovJ` を送り、応答後にモード7と途中の角度を確認します。`Stop` 後の角度は100 ms 後も同値でした（例 5.88°）。モード5に戻り、続く0°の指令も完了しました。型付きクライアントの要求 ID 照合も通過しました。
5. 全接続を閉じ、同じサーバーに再接続して同じ試験を繰り返しました。プロセス一式を再起動して再試行し、合計4周が成功しました。別試験では `RobotMode` の応答を保留して Future をキャンセルし、サーバーでの取消受信とクライアントでの取消完了を確認しました。

## マージ版での統合試験（#110）

[PDU RPC #96](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/pull/96) を含む `9385cc31` を変更せず、上記と同じ Core と Endpoint でビルドしました。SHM 関連9件を含む CTest 39件と、ポーリングサーバーによる4周の試験、キャンセル試験が通過しました。293バイトの要求はブリッジを通過します。

### Manifest と MuJoCo での切り分け

Linux の隔離環境で Nova5、MuJoCo 3.16.0、Runtime `d94af22e`、PDU ROS `1cd192e3`、ROS 2 Jazzy を使いました。対象は上記の4サービスです。試験用のランナーで `HAKO_ROBOT_ARM_CONTROLLER_PLUGIN` を有効にし、`ManifestFactoryConfig.async_rpc_service_definition_path` にサービス定義を指定しました。Manifest に `HAKO_ROBOT_SERVICE` と ServoModel を使う試験用プラグインを登録し、GetAngle は物理更新後の第1軸を度で返すようにしました。標準の起動設定は変更していません。

| 構成 | 観測結果 |
| --- | --- |
| ROS 生成の共有 TCP 設定に SHM クライアントを追加 | 通常の TCP Endpoint で role がなく起動に失敗。server を加えても RobotMode はタイムアウト |
| 専用4ポートに変更し、各 ROS クライアントに全接続先を指定 | RobotMode がタイムアウト |
| さらにクライアントごとにサービス定義と接続先を1つに限定 | 要求が SHM に到着。Runtime が status 3、result 3 を返す。ROS を介さない型付きクライアントでも再現 |
| さらにヒープなしの短い要求だけを診断用に補正 | ROS 2 → TCP → rpc-bridge → SHM → Manifest → MuJoCo で移動・角度取得・停止に成功 |

[Runtime の受信判定](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/d94af22ef81b8dae52b8094518146673a6846d06/include/hakoniwa/robot_runtime/plugin/robot_plugin.hpp#L247-L262) が参照する RobotMode のバッファは1,328バイトです。メタデータの `heap_off` と `total_size` は293で、`base_off` 24 と `sizeof(WirePacket)` 272 の合計296を下回りました。試験中だけ、RobotMode、GetAngle、Stop の要求末尾にゼロを3バイト追加して両フィールドを296に設定し、MovJ は360のままとしました。

- ROS 2 から第1軸55°を指令するとモードは5から7に変わり、途中の角度は5.66°でした。Stop 直後は6.12°、200 ms 後は6.04°で、モード5に戻りました。
- 上記の補正を使った別の型付きクライアント試験では、移動中の3.38°で切断し、再接続後に19.52°を観測して停止できました。保留した RobotMode のキャンセルも両端で確認しました。

### 修正前の Registry と設定値の照合

[上流への追試報告](https://github.com/hakoniwalab/hakoniwa-robot-runtime/issues/90#issuecomment-7902721546)の値を示します。単位はバイトです。Registry `428115be` の `pdu_size/*/*Packet.txt` と、PDU ROS 生成のサービス定義、Core のチャネル作成ログ、Python の初期値をエンコードした結果を比較しました。

| パケット | Registry 固定部 | 設定の baseSize | チャネル容量 | Python の base_off / heap_off / total_size |
| --- | ---: | ---: | ---: | --- |
| RobotMode、GetAngle、Stop 要求 | 272 | 280 | 1328 | 24 / 293 / 293 |
| MovJ 要求 | 336 | 344 | 1392 | 24 / 360 / 360 |
| RobotMode、GetAngle、MovJ 応答 | 400 | 408 | 1456 | 24 / 424 / 424 |
| Stop 応答 | 272 | 280 | 1328 | 24 / 296 / 296 |

[PDU ROS のサイズ計算](https://github.com/hakoniwalab/hakoniwa-pdu-ros/blob/1cd192e369676e7f7fd856872b4658130056f833/hakoniwa_pdu_ros/service_config_generator.py#L192-L218)は最後のメンバーの末尾に8を足して8バイト境界に丸めます。生成された `pdudef.json` の RPC 定義は空で、[PDU RPC が登録する容量](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/blob/9385cc317c0f9a859ff7edb1778f52d09c3cce07/src/rpc_server_endpoint_impl.cpp#L103-L123)は、固定部にヒープ1024とメタデータ24を加えた値です。

両側の全 baseSize を Registry とそろえると、RobotMode の受信容量は1320になりました。要求自体は293バイトのままで同じ拒否を再現し、診断用の3バイト補正を併用すると型付きクライアントで2周成功しました。

[Runtime #90 に結果を報告](https://github.com/hakoniwalab/hakoniwa-robot-runtime/issues/90#issuecomment-7902266581)しました。

## 8バイト境界の修正後の再試験（#114）

[Registry #49](https://github.com/hakoniwalab/hakoniwa-pdu-registry/pull/49) と [PDU Python #75](https://github.com/hakoniwalab/hakoniwa-pdu-python/pull/75) を組み合わせ、Dobot の型を再生成しました。新しいコンバーターが使う `build_pdu` は以前の Python 版にはありません。Dobot の独立した ROS 2 環境でも Foundation と同じ PDU Python の固定コミットを使います。インストール時には[実際の要求の長さとメタデータ](../../tools/dobot/check_packets.py)を検査します。

診断用の補正を外し、上記の4サービスを個別接続で再試験しました。サービス定義の容量と Runtime の境界検査は維持しています。

- RobotMode、GetAngle、Stop の `base_off / heap_off / total_size` は 24 / 296 / 296、MovJ は 24 / 360 / 360 でした。
- ROS 2 Jazzy から試験用 Manifest プラグインと Nova5 の MuJoCo モデルまで、モード5 → 7、移動中の5.66°、Stop 直後の6.00°、200 ms 後の5.92°とモード5を確認しました。
- 別の型付きクライアントでも2周成功しました。移動中の3.86°で切断して再接続後の26.64°で停止を指令する試験と、保留要求のキャンセル試験も通過しました。

[再試験結果を上流に報告](https://github.com/hakoniwalab/hakoniwa-robot-runtime/issues/90#issuecomment-7903783577)しました。共有 TCP では引き続き role のエラーがあり、server の追加だけではタイムアウトします。上流では [PDU RPC #97](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/issues/97) で対応を検討しています。標準の Dobot 構成は既存の直接 TCP 経路を維持します。

## 共有 TCP での再試験（#118）

[Endpoint #81](https://github.com/hakoniwalab/hakoniwa-pdu-endpoint/pull/81) と [PDU RPC #98](https://github.com/hakoniwalab/hakoniwa-pdu-rpc/pull/98) を組み合わせると、上記の role エラーとタイムアウトが解消しました。新しいブリッジは Endpoint が提供する `take_opened_endpoints()` を使い、受信開始前に RPC の定義とコールバックを登録します。両方の固定値を同時に更新します。

Linux x86_64 の隔離環境で、#114 と同じ4サービス、試験用プラグイン、Nova5 の物理モデルを使いました。

1. ROS 2 Jazzy で生成した TCP 設定（`127.0.0.1:54020`、`expected_clients: 4`）をそのまま使用します。ブリッジ側のサービス定義にサービスごとの SHM クライアントを追加します。クライアントごとの接続先の絞り込みやパケットの補正は不要です。
2. `rpc-bridge` の起動後にシミュレーションを開始し、ROS のサービスノードを起動します。第1軸55°の MovJ でモード5から7に遷移し、移動中の10.46°を観測しました。Stop 直後は15.33°、200 ms 後は15.19°でモード5に戻りました。
3. ブリッジとシミュレーターを維持して ROS サービスノードだけを再起動します。セッション番号が1～4から5～8に変わり、同じ試験が再度通過しました。新規起動と明示的に server を指定した場合も別途確認しました。

共有ポートを使った型付きクライアントの別試験では、動作中の3.50°で切断し、再接続後の25.55°で停止を指令しました。保留した RobotMode のキャンセルも両端で確認しました。従来の4ポートによるポーリング試験と、SHM 有効の CTest 42件も通過しました。

[上流への報告](https://github.com/hakoniwalab/hakoniwa-robot-runtime/issues/90#issuecomment-7907465924)はこの試験構成での結果です。高負荷時の受信キュー上限や全サービスの移行は対象外です。標準の Dobot 構成は引き続き直接 TCP を使います。
