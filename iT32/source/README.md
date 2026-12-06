# iT32 V1.18 主控组循环拨轮版源码

从神牛取得 [iT32 V1.18 原厂固件](https://godox.com/product-e/iT32-X5.html)。使用 Python 3.12，在仓库根目录运行以下命令，将输出参数指向一个新文件。

```sh
python -m pip install capstone==5.0.7 keystone-engine==0.9.2
python iT32/source/build_release.py --input /path/to/Godox_iT32_V1.18.zip --output /path/to/iT32_V1.18.bin
```

构建器先从原厂镜像重建 TTL14 基线，随后应用以两个基线镜像逐字节比较得到的 X3Pro 手动同步补丁数据。之后执行高速拨轮和循环列表补丁。每个阶段校验输入或输出 SHA-256。最终 BIN 应与 [iT32_V1.18.bin](../iT32_V1.18.bin) 逐字节一致，校验值见 [SHA256SUMS.txt](../SHA256SUMS.txt)。

`build_ring.py` 与发布 ZIP 所附源码一致，可用于已有匹配高速拨轮基线的情况。
