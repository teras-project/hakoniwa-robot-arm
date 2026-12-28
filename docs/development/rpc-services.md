# 非同期 RPC サービスを共通アプリで使う

共通アプリ `robot-arm-hakoniwa-asset` は、[Robot Runtime の非同期 RPC](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/d94af22ef81b8dae52b8094518146673a6846d06/docs/configuration.md#24-robots非同期-rpc-のサービス) で要求を受け付けられます。サービスの定義ファイルを `--rpc-service-config` で渡します。指定しない場合の動作は従来と同じです。

## 適用範囲

- 使えるのは、Asset Manifest の `robots` にサービスを書いた構成です。通信には Core の共有メモリを使うため、クライアントも同じホストで動かします。
- `robots` のサービスと `--rpc-service-config` は必ず組で指定します。片方だけでは、起動時に `Manifest services must be paired with --rpc-service-config` と表示して停止します。
- サービスを共有ライブラリのプラグインで実装する場合は、`python tools/recipe/<robot>.py build --controller-plugin` でビルドします。付けずにビルドすると、起動時に `service plugins are disabled` と表示して停止します。
- 直接起動する場合のオプションです。Recipe の `configure`、`install.sh`、`run.sh` からは、まだ指定できません。

## Dobot 仮想サービスの設定との使い分け

| | 共通アプリの非同期 RPC | Dobot 仮想サービス |
| --- | --- | --- |
| 実行ファイル | `robot-arm-hakoniwa-asset` | `robot-arm-dobot-asset`（Nova5 専用） |
| オプション | `--rpc-service-config` | `--service-config` と `--rpc-endpoint` |
| 設定ファイル | Core のサービス定義 `service.json` | PDU-RPC の `rpc-server-services.json` と `endpoints/dobot_virtual.json` |
| 設定の作り方 | Robot Runtime の `tools/gen_rpc_service_config.py` | `ros2 run hakoniwa_dobot configure` |
| 通信 | Core の共有メモリ（同じホスト） | TCP（別ホストやコンテナからも接続できる） |
| 処理の実装 | Manifest の `robots` に書いたプラグイン | 専用アプリに組み込み |
| 用途 | 独自のサービスを機種を問わず追加する | ROS 2 から Dobot 公式と同じサービスを使う |

2つの設定ファイルは形式が異なり、互いに流用できません。Nova5 を Dobot 公式のサービスで操作する場合は、これまでどおり [Dobot 仮想サービスの手順](dobot-build.md)を使います。

## 使用例

SO-101 に `ServoJ`、`Stop`、`GetAngle` を追加する例です。プラグインとサービス定義の作り方は、[Robot Runtime の手順](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/d94af22ef81b8dae52b8094518146673a6846d06/docs/howto-add-async-service.md)にあります。

1. Manifest に `robots` を追加します。

   ```json
   "robots": [
     {
       "name": "SO101",
       "plugin": { "library": "/abs/path/to/libmy_servoj.so" },
       "services": [
         { "name": "ArmService/ServoJ/SO101" },
         { "name": "ArmService/Stop/SO101" },
         { "name": "ArmService/GetAngle/SO101" }
       ]
     }
   ]
   ```

2. 同じ Manifest から `service.json` を生成します。
3. Manifest と `service.json` を組で渡して起動します。

   ```bash
   robot-arm-hakoniwa-asset \
     --manifest /abs/path/to/asset-manifest.json \
     --rpc-service-config /abs/path/to/service.json \
     --realtime-sync-cycle-msec 20 --no-viewer
   ```

オプションの解釈と、指定したパスが Robot Runtime に渡ることは CTest の `robot-arm-rpc-service-config-*` で確認します。Ubuntu 24.04 の Nova5 単体ビルドで共通アプリの5件を実行します。実際の RPC 通信はこの試験の対象外です。

[開発ガイド](README.md)
