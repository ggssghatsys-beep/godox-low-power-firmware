# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

V100 五个卡口的 TTL 联测固件使用下表原下载地址。[RC2 历史快照与合集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc2)保留当时的版本。

[iT32](iT32/) · [V100](V100/) · [其他闪光灯固件看这里](https://github.com/shengmojiaogexing/godox-firmware-lab)

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | 普通版 iT32 V1.18，修正主控收到热靴高速同步信号时漏显 H 图标的问题，包含此前的快速选灯和步长菜单修正 | [正式发布](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-hss-display) · [iT32_V1.18.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/iT32/iT32_V1.18.bin) · [本次修正源码](iT32/source/hss-display/) · [中文手册](iT32/iT32-使用说明.html) |
| [V100](V100/) | V100 C（Canon） | [V100C_V1.11.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V100N_V1.05.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony），含 M256-test1 半按快门改动 | [V100S_V1.06.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V100F_V1.03.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V100O_V1.04.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/V100/V100O_V1.04.bin) |

V100 更新了五个卡口的 TTL 功率换算。使用扩展无线 TTL 时，主控选择 TX Linear，从灯选择 RX Auto。索尼版包含 M256-test1 半按快门改动。[版本说明与收发验证](V100/README.md)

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
7bd2c7701641bbb476f81fefca4ecd91a86c9acf7c91870160d08225a25904e1  iT32/iT32_V1.18.bin
7b6c4b4a026e23d34583caea647cb30a5017f69526c1f1576a84ffb7456ee15c  V100/V100C_V1.11.bin
c1b8bbc973d8d78f42a5adde1d179b61a7a26d57b2dbc03b4aa7c5ded5d48ea8  V100/V100N_V1.05.bin
2c963fe6fd45f335f05b5a0dab98fca6ecf3337513f86a353848196f9f2ed199  V100/V100S_V1.06.bin
45ecb8bf796456e2795c65cb32352520f4f81b05353456af0c4bbdd335a99af7  V100/V100F_V1.03.bin
c7a8e77882df4eda92abccca00f89d39a4757f6bc200f58a06bc8bc47ddf7a21  V100/V100O_V1.04.bin
```

</details>
