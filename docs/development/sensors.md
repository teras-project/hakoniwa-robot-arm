# センサの実装を選ぶ準備

センサ（関節のエンコーダ、力覚、IMU、LiDAR、カメラなど）を使うときだけ必要です。センサの設定の `implementation` で、センサごとに実装を選びます（書き方は [hakoniwa-robot-runtime の設定](https://github.com/hakoniwalab/hakoniwa-robot-runtime/blob/main/docs/configuration.md#34-センサopt-in)）。選んだ実装を、アームのビルドに組み込んでおきます。

既定は `reference`（真の値だけを返す参照実装）です。ライブラリは要らず、[hakoniwa-sensor-adapter](https://github.com/hakoniwalab/hakoniwa-sensor-adapter) をアームのリポジトリと同じ階層に置くだけで、ソースから一緒にビルドされます。SO-101 の既定のセンサ（作業台の上の LiDAR、手首の力覚）は、これで動きます。

| 実装 | 対応するセンサ | 用意するもの |
| --- | --- | --- |
| `reference` | LiDAR（一瞬で撮る方式）、力覚、関節のエンコーダ。どれも真の値だけ（誤差なし） | [hakoniwa-sensor-adapter](https://github.com/hakoniwalab/hakoniwa-sensor-adapter) を同じ階層に置く。ライブラリは不要 |
| `hakoniwa` | 全種類 | 箱庭ラボが提供するライブラリです。[箱庭ラボにお問い合わせください](https://hakoniwa-lab.net/contact/)。 |
| `airsim` | IMU、地磁気、気圧、GPS | [hakoniwa-sensor-adapter-airsim](https://github.com/hakoniwalab/hakoniwa-sensor-adapter-airsim) をビルドします（C++17 と Boost のヘッダが必要）。 |
| `gazebo` | 関節のエンコーダ（真値）、力覚、IMU、地磁気、気圧、GPS | [hakoniwa-sensor-adapter-gazebo](https://github.com/hakoniwalab/hakoniwa-sensor-adapter-gazebo) をビルドします（gz-sensors が必要。pixi か Docker で入れる手順がその README にあります）。リンクには gz-sensors のライブラリも要ります。 |

`airsim` のライブラリを作るコマンド（アームのリポジトリと同じ階層で実行）:

```bash
git clone https://github.com/hakoniwalab/hakoniwa-sensor-adapter.git
git clone https://github.com/hakoniwalab/hakoniwa-sensor-adapter-airsim.git
cmake -S hakoniwa-sensor-adapter-airsim -B hakoniwa-sensor-adapter-airsim/build -DCMAKE_BUILD_TYPE=Release
cmake --build hakoniwa-sensor-adapter-airsim/build -j
```

レシピの `configure --sensors` と `build --sensors` は、次の環境変数から CMake に渡します。

| 変数 | 値 |
| --- | --- |
| `HAKO_ROBOT_ARM_SENSOR_IMPLEMENTATIONS` | 組み込む実装の名前をセミコロンで並べる。既定は `reference`（例：`hakoniwa;reference`） |
| `HAKO_ROBOT_ARM_SENSOR_LIBRARIES` | `reference` 以外の実装のライブラリ（`airsim` なら `hakoniwa-sensor-adapter-airsim/build/libhakoniwa_sensor_adapter_airsim.a`）。`reference` だけなら要らない |
| `HAKO_ROBOT_ARM_SENSOR_HOST_MODELS` | 任意。`HAKO_ROBOT_ARM_SENSOR_IMPLEMENTATIONS` に並べた実装のうち、センサ以外のモデル（力覚に加わる振動など）も提供するものの名前。`reference` にはないので、`reference` だけなら設定しない |
| `HAKO_ROBOT_ARM_SENSOR_ADAPTER_ROOT` | 任意。hakoniwa-sensor-adapter を同じ階層以外に置いたときの場所 |

追加のライブラリなしで（OSS だけで）使える範囲と、ライブラリが要る機能は次のとおりです。

| 機能 | OSS だけ（`reference`） | 追加のライブラリ |
| --- | --- | --- |
| LiDAR・力覚・関節のエンコーダの真の値 | 使える | 不要 |
| IMU・地磁気・気圧・GPS | 使えない | `airsim`、`gazebo`（どちらも OSS を自分でビルド）または `hakoniwa` |
| 誤差やノイズを含むセンサ、カメラなど残りの種類 | 使えない | 実装ごとに異なる（上の「実装」の表を参照） |
| 力覚に加わる振動（`HAKO_ROBOT_ARM_SENSOR_HOST_MODELS`） | 使えない | `hakoniwa` |

OSS だけで SO-101 のセンサを使う場合、環境変数は設定しません。[ホストの準備](host-setup.md)の手順3と [SO-101 のモデル生成](../examples/so101-grasp.md#1-so-101のモデルを生成する)の後、`hakoniwa-robot-arm` のルートで実行します。

```bash
git clone https://github.com/hakoniwalab/hakoniwa-sensor-adapter.git ../hakoniwa-sensor-adapter
python tools/recipe/so101.py configure --sensors --headless --realtime-sync-cycle-msec 20
python tools/recipe/so101.py build --sensors
python tools/recipe/so101.py doctor
python tools/recipe/so101.py start
python tools/recipe/so101.py status
python tools/recipe/so101.py stop
```

画面を出さない場合も、`--headless` は `configure` だけに付けます。センサ入りのビルドは画像の描画に GLFW を使うため、`build --sensors --headless` は macOS ではリンクに失敗します。

- 設定で選んだ実装がリンクされていないと、起動時に理由を示して止まります。
- 定義ファイルの書き方は実装ごとに違います（`airsim` は Project AirSim のセンサの JSON、`gazebo` は SDFormat を JSON に写したもの）。
- SO-101 では、`configure --sensors` が既定のセンサの組（`recipes/so101/config/sensors/so101-sensors.json`、`reference`）を選びます。箱庭ラボの実装の組を使うときは、`configure --sensors --sensor-implementation hakoniwa`（`so101-sensors-hakoniwa.json`）にし、上の 2 つで `hakoniwa` とそのライブラリを渡します。

[環境別の手動構築](README.md#手動構築)
