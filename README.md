# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

[V100 五卡口 RC2 联测版](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc2)提供 C、F、N、O、S 各自的 BIN、五口合集和 SHA-256。

[iT32](iT32/) · [V100](V100/) · [其他闪光灯固件看这里](https://github.com/shengmojiaogexing/godox-firmware-lab)

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | 普通版 iT32 V1.18，修正主控快速选灯 M/A 引闪与造型灯长按，含机顶与从属步长菜单 | [正式发布](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-quick-select) · [iT32_V1.18.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/iT32/iT32_V1.18.bin) · [本次修正源码](iT32/source/quick-select/) · [中文手册](iT32/iT32-使用说明.html) |
| [V100](V100/) | V100 C（Canon） | [V100C_V1.11.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V100N_V1.05.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony），M256-test1 半按快门测试版 | [V100S_V1.06.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V100F_V1.03.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V100O_V1.04.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100O_V1.04.bin) |

V100 C、F、N、O 使用 RC2 联测版。索尼 S 口使用基于 RC2 的 M256-test1，已通过机顶单灯 M 档热靴仿真，半按快门待实机验证。[版本说明与复建资料](V100/README.md)

iT32 在机顶和从属模式下可从下拉菜单右上角进入「步长」。主控模式可从下拉快捷菜单进入「联调」，选择整体或选定组调光。联调数值页上滑回主控后，再下拉会直接回到数值页，保留组别和调整值。功率页从右侧边缘左滑进入逐组变焦页，反向滑动返回。AUTO 显示空条，24 mm 亮第一格。

### iT32 分区闪光中间测试版

- [中间版本说明、固件及源码](iT32/experimental/selective-flash/)，包含测试包和开发审查记录。该版仍待完成与实机验证。

### V100 群拍无预设稳定版

- [V100 R5 五卡口](V100/stable/)按机身卡口选择 BIN，支持 All-Shoot 群拍。

点击表格中的 BIN 文件名即可直接下载。用 **Godox G3 V1.1 或更高版本**刷写。V100 要按机身卡口选文件。iT32 可在关机时按住 SET 再连接 USB。原厂固件和升级工具见 [iT32 固件页](https://godox.com/firmware-flash/)、[V100 支持页](https://www.godox.com/product-b/Flash/V100.html)和 [Godox G3 下载页](https://www.godox.com/firmware-launcher-installers/)。

本页为改版固件。文件名及设备显示版本号沿用原厂版本，可用以下校验值区分。未逐一卡口实测的操作以相应版本的验证说明为准。

<details>
<summary>固件 SHA-256</summary>

```text
5e8375c1b21aaff5c90f3f5d877a84ef0ad8bbfd780e8881b65bd53cc5433cce  iT32/iT32_V1.18.bin
f43a4cf8cd5fbd6d3dafa2427e8ec1a93a536e0e0614d2f1ca97e4d68fdb213a  V100/V100C_V1.11.bin
091135672f1325800ef326a3db28696fa1495c9e21044a40ede52b42eb6ab1c1  V100/V100N_V1.05.bin
9f1e030a5b291c16962e630d87aa10cb6dd54113eac657f7b29e96a277ba2273  V100/V100S_V1.06.bin
72414aba0964c96366c698e2c683a887b8ca9afb31e022dff2209274203c56f3  V100/V100F_V1.03.bin
04e7c9adff418f57e72a920afbd4e8fb31c5f42ef293a341dbac1578a05d433e  V100/V100O_V1.04.bin
```

</details>
