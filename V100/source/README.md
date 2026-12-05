# V100 R5 测试版 10 补丁源码

这份源码对应[上一级目录的五卡口 BIN](../)。选择与灯体卡口一致的原厂 ZIP 或解压后的 BIN。原厂文件可从[神牛 V100 支持页](https://www.godox.com/product-b/Flash/V100.html)下载。

使用 Python 3.12，从仓库根目录运行以下命令。示例构建 N 口，其他卡口可将 mount 参数改为 C、F、O 或 S，并换用该口的原厂文件。

```sh
python -m pip install -r V100/source/requirements.txt
python V100/source/build_test10.py --mount N --input /path/to/Godox_Firmware_V100N_V1.05.zip --output /path/to/V100N_V1.05.bin
```

输出路径应指向一个新文件。构建器会校验原厂镜像的 SHA-256、启动前缀、补丁区后的数据，以及输出是否与发布的 BIN 完全一致。各卡口的发布哈希见[仓库首页](../../README.md)。
