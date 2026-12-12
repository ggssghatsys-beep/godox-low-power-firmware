# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

**V100 RC9 主控导航性能预览**。下表五个 V100 下载地址均指向此版。主控右滑打开聚合菜单，子页可短按实体开机键回主控，左下角变焦按钮可直接进入分组焦距页。本轮五个卡口均完成固件仿真，实机复测待完成。 [按卡口选固件](V100/experimental/rc9-navigation-preview/) · [固定版本与校验文件](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc9-navigation-preview) · [源码、重建与回放](V100/source/rc9-navigation-preview/)

[iT32](iT32/) · [V100](V100/) · [其他闪光灯固件看这里](https://github.com/shengmojiaogexing/godox-firmware-lab)

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | 普通版 iT32 V1.18，优化无光控主控、无线从属和已挂接 X5 的机顶空闲开销，支持充电时自动熄屏 | [下载 BIN](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/it32-v1.18-mounted-idle/iT32_V1.18.bin) · [发布说明](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-mounted-idle) · [源码与重建](iT32/source/mounted-idle/) · [下载中文手册](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/it32-v1.18-mounted-idle/iT32-Manual.html) |
| [V100](V100/) | V100 C（Canon） | [V100C_V1.11.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V100N_V1.05.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony），含 M256-test1 半按快门改动 | [V100S_V1.06.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V100F_V1.03.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V100O_V1.04.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100O_V1.04.bin) |

V100 五个卡口已修复下拉菜单中造型灯按钮右上角的两条白线。五口均已更新 TTL 功率换算。使用扩展无线 TTL 时，主控选择「精准线性协议」，从灯选择「TTL 接收 Auto」。主控默认选项为「Godox协议」。索尼版包含 M256-test1 半按快门改动。[版本说明与收发验证](V100/README.md)

iT32 的 TTL 发射选项为「Godox协议」和「精准线性协议」。在机顶和从属模式下可从下拉菜单右上角进入「步长」。主控模式可从下拉快捷菜单进入「联调」，选择整体或选定组调光。联调数值页上滑回主控后，再下拉会直接回到数值页，保留组别和调整值。功率页从右侧边缘左滑进入逐组变焦页，反向滑动返回。AUTO 显示空条，24 mm 亮第一格。

### iT32 分区闪光中间测试版

- [中间版本说明、固件及源码](iT32/experimental/selective-flash/)，包含测试包和开发审查记录。该版仍待完成与实机验证。

### V100 群拍无预设稳定版

- [V100 R5 五卡口](V100/stable/)按机身卡口选择 BIN，支持 All-Shoot 群拍。

点击表格中的 BIN 文件名即可直接下载。用 **Godox G3 V1.1 或更高版本**刷写。V100 要按机身卡口选文件。iT32 可在关机时按住 SET 再连接 USB。原厂固件和升级工具见 [iT32 固件页](https://godox.com/firmware-flash/)、[V100 支持页](https://www.godox.com/product-b/Flash/V100.html)和 [Godox G3 下载页](https://www.godox.com/firmware-launcher-installers/)。

本页为改版固件。文件名及设备显示版本号沿用原厂版本，可用以下校验值区分。未逐一卡口实测的操作以相应版本的验证说明为准。

<details>
<summary>固件 SHA-256</summary>

```text
97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb  iT32/iT32_V1.18.bin
c7614898eda15f497d515825cb98604d1e77ed13ff583606a5600468c10d06af  V100/V100C_V1.11.bin
9e5a5a6d6096edb869695036f8dc8ede50264a396f14ce9836ba231722e5be95  V100/V100N_V1.05.bin
1d55e7d980da131e65b42d3dc88933e41c1072d6336fcafd9dbf65609917dd87  V100/V100S_V1.06.bin
c7ae6561106328ecc82dfbc145be172c997d38b033a64fdc38cf146726395f7f  V100/V100F_V1.03.bin
8b711a58aad9711b2068412cc5972551252e0da21a456a78f268eb32266e260d  V100/V100O_V1.04.bin
```

</details>
