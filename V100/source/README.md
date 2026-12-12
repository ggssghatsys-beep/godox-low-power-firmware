# V100 固件源码

当前五口下载对应 **RC9 主控导航性能预览**。源码与验证包附带五个固定构建输入、汇编与 Python 补丁、回放工具和原始验证记录。使用包内 BUILD.md 的命令可重建各口 BIN。五口均经过固件仿真，本轮实机复测待完成。[重建说明](rc9-navigation-preview/) · [源码与验证 ZIP](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100-RC9-navigation-source-tests.zip) · [固件和下载校验](../experimental/rc9-navigation-preview/)

<details>
<summary>本次重建输出的 SHA-256</summary>

```text
c7614898eda15f497d515825cb98604d1e77ed13ff583606a5600468c10d06af  V100C_V1.11.bin
9e5a5a6d6096edb869695036f8dc8ede50264a396f14ce9836ba231722e5be95  V100N_V1.05.bin
1d55e7d980da131e65b42d3dc88933e41c1072d6336fcafd9dbf65609917dd87  V100S_V1.06.bin
c7ae6561106328ecc82dfbc145be172c997d38b033a64fdc38cf146726395f7f  V100F_V1.03.bin
8b711a58aad9711b2068412cc5972551252e0da21a456a78f268eb32266e260d  V100O_V1.04.bin
```

</details>

## 历史源码

原 RC9 阶段候选有独立的构建输入与成品校验值。[原 RC9 阶段候选源码与复建](rc9-preview/)

### R5 测试版 10

以下脚本用于重建历史 R5 测试版 10。选择与灯体卡口一致的原厂 ZIP 或解压后的 BIN。历史 F 口和 S 口测试另含下面对应的热靴补丁。[神牛 V100 支持页](https://www.godox.com/product-b/Flash/V100.html)

使用 Python 3.12，从仓库根目录运行以下命令。示例构建 N 口，其他卡口可将 mount 参数改为 C、F、O 或 S，并换用该口的原厂文件。

```sh
python -m pip install -r V100/source/requirements.txt
python V100/source/build_test10.py --mount N --input /path/to/Godox_Firmware_V100N_V1.05.zip --output /path/to/V100N_V1.05.bin
```

输出路径应指向一个新文件。构建器会校验原厂镜像的 SHA-256、启动前缀、补丁区后的数据，以及输出是否与测试版 10 基线一致。

### 构建 F 口回放防跳档测试版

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

### 构建 S 口热靴功率兼容测试版

```sh
python V100/source/build_test10.py --mount S --input /path/to/Godox_Firmware_V100S_V1.06.zip --output /path/to/V100S-R5-test10-base.bin
python V100/source/build_v100s_hotshoe.py /path/to/V100S-R5-test10-base.bin /path/to/V100S_V1.06.bin
python V100/source/verify_v100s_hotshoe.py /path/to/V100S-R5-test10-base.bin /path/to/V100S_V1.06.bin
```

验证器需要上节的 Unicorn 依赖。
