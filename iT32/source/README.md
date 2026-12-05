# iT32 V1.18 正式版补丁源码

这份源码对应上一级目录中的 [iT32 V1.18 1/1024 正式版](../iT32_V1.18.bin)，包含五卡口群拍、八槽预设、16 组和佳能 X5C/Cm 单灯 M 档半按回写修复。

## 构建

使用 Python 3.12，并从[神牛 iT32 产品页](https://godox.com/product-e/iT32-X5.html)下载 V1.18 原厂固件。输入可为官方 ZIP 或解压得到的 BIN。以下命令从本仓库根目录运行，输出路径应指向一个新文件。

```sh
python -m pip install capstone==5.0.9 keystone-engine==0.9.2
python iT32/source/build_stable.py --input /path/to/Godox_iT32_V1.18.zip --output /path/to/iT32_V1.18.bin
```

构建器检查原厂镜像、X5 子镜像和输出文件。正式版输出的 SHA-256 如下。

```text
5503edccafba9d693cc2dc27cb1be771d48074983e91cf1d6d6a90c5a740fa00
```
