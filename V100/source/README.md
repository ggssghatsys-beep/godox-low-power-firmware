# V100 R5 测试版 10 补丁源码

- [RC9 五卡口阶段候选源码与复建](rc9-preview/)

这份源码对应[上一级目录的五卡口 BIN](../)。选择与灯体卡口一致的原厂 ZIP 或解压后的 BIN。F 口和 S 口当前下载需要在原测试版 10 的基础上应用下面对应的热靴补丁。原厂文件可从[神牛 V100 支持页](https://www.godox.com/product-b/Flash/V100.html)下载。

使用 Python 3.12，从仓库根目录运行以下命令。示例构建 N 口，其他卡口可将 mount 参数改为 C、F、O 或 S，并换用该口的原厂文件。

```sh
python -m pip install -r V100/source/requirements.txt
python V100/source/build_test10.py --mount N --input /path/to/Godox_Firmware_V100N_V1.05.zip --output /path/to/V100N_V1.05.bin
```

输出路径应指向一个新文件。构建器会校验原厂镜像的 SHA-256、启动前缀、补丁区后的数据，以及输出是否与测试版 10 基线一致。各卡口当前下载的哈希见[仓库首页](../../README.md)。

## 构建 F 口回放防跳档测试版

```sh
python V100/source/build_test10.py --mount F --input /path/to/Godox_Firmware_V100F_V1.03.zip --output /path/to/V100F-R5-test10-base.bin
python V100/source/build_v100f_playback.py /path/to/V100F-R5-test10-base.bin /path/to/V100F_V1.03.bin
```

第二步校验 V100F 测试版 10 的完整镜像哈希，再写入富士热靴的单灯 M 档补丁。

离线验证另需 Unicorn 2.1.4。

```sh
python -m pip install unicorn==2.1.4
python V100/source/verify_v100f_playback.py /path/to/V100F-R5-test10-base.bin /path/to/V100F_V1.03.bin
```

## 构建 S 口热靴功率兼容测试版

```sh
python V100/source/build_test10.py --mount S --input /path/to/Godox_Firmware_V100S_V1.06.zip --output /path/to/V100S-R5-test10-base.bin
python V100/source/build_v100s_hotshoe.py /path/to/V100S-R5-test10-base.bin /path/to/V100S_V1.06.bin
python V100/source/verify_v100s_hotshoe.py /path/to/V100S-R5-test10-base.bin /path/to/V100S_V1.06.bin
```

验证器需要上节的 Unicorn 依赖。
