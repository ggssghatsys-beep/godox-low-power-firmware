# iT32 V1.18 带预设逐组变焦版源码

当前 [BIN](../iT32_V1.18.bin) 的 SHA-256 见 [校验文件](../SHA256SUMS.txt)。变焦、触控、档位及刷新补丁的源码和改动说明在 [zoom/](zoom/) 中。

## 从原厂固件重建

使用 Python 3.12、Zig 0.16.0 和 [神牛 iT32 V1.18 原厂固件](https://godox.com/firmware-flash/)。先重建循环拨轮基线，再应用变焦补丁。输出路径请指向新文件。

```sh
python -m pip install capstone==5.0.7 keystone-engine==0.9.2
mkdir ring-base
python iT32/source/build_release.py --input /path/to/Godox_iT32_V1.18.zip --output ring-base/iT32_V1.18.bin
python -m zipfile -c ring-base.zip ring-base/iT32_V1.18.bin
python iT32/source/zoom/build_zoom_step.py ring-base.zip /path/to/iT32_V1.18.bin --zig /path/to/zig
```

也可以使用[历史循环拨轮版 ZIP](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-group-ring)作为最后一步的基线。构建器会校验基线的 SHA-256，并从基线生成加粗字形。
