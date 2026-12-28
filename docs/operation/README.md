# インストールしたシミュレータを動かす

[機種別の対応表](../reference/robots.md)を確認し、[インストール](../installation/README.md)で選んだ機種・構成・作業先を使います。起動中のシミュレータを停止してから、別の機種の起動や自動試験、再構築を行ってください。

| やりたいこと | 操作手順 |
| --- | --- |
| 自動のデモ軌道を再生する | [Ubuntu・macOS の run.sh](standalone.md) / [Windows の run.ps1](standalone.md#windows-native-で操作する) |
| Excavator の走行と4関節の動作を確認する | [Ubuntu・macOS の移動モデル](../installation/standalone.md#mathscavator9000-の移動モデル) |
| DualSense で操作する | [ゲームパッド用の起動と停止](../installation/standalone.md#dualsense-で手動操作する) |
| ROS 2 経由で仮想アームを動かす | [Humble・Jazzy の3端末を準備](ros2.md) → [指令と応答を確認](ros2.md#仮想アームに指令を送る) → [停止](ros2.md#停止する) |
| コンテナ内で画面なしの試験をする | [Docker-only の docker/arm.bash](../installation/docker.md) |

[画面が開かない、起動できないとき](troubleshooting.md) · [機種ごとの関節名](../reference/robots.md) · [専用のデモ](../examples/README.md)
