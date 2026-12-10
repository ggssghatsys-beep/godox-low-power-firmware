# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

[V100 五卡口 RC2 联测版](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc2)提供 C、F、N、O、S 各自的 BIN、五口合集和 SHA-256。

[iT32](iT32/) · [V100](V100/) · [其他闪光灯固件看这里](https://github.com/shengmojiaogexing/godox-firmware-lab)

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | 普通版 iT32 V1.18，机顶与从属步长菜单修正，含 TTL 协议选择与 P1–P8 预设 | [正式发布](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-step-menu) · [BIN](iT32/iT32_V1.18.bin) · [源码](iT32/source/ttl-duplex/) · [中文手册](iT32/iT32-使用说明.html) |
| [V100](V100/) | V100 C（Canon） | [V1.11](V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V1.05](V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony） | [V1.06 热靴功率兼容测试](V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V1.03 回放防跳档测试 4](V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V1.04](V100/V100O_V1.04.bin) |

V100 文件夹已更新为 R5 测试版 10。五个卡口均可下载，对应的 [版本说明](V100/README.md) 和 [构建源码](V100/source/) 也在该目录。已逐卡口复建并核对发布文件，测试版 10 的操作验证来自固件仿真。

iT32 在机顶和从属模式下可从下拉菜单右上角进入「步长」。主控模式可从下拉快捷菜单进入「联调」，选择整体或选定组调光。联调数值页上滑回主控后，再下拉会直接回到数值页，保留组别和调整值。功率页从右侧边缘左滑进入逐组变焦页，反向滑动返回。AUTO 显示空条，24 mm 亮第一格。

### iT32 分区闪光中间测试版

- [中间版本说明、固件及源码](iT32/experimental/selective-flash/)，包含测试包和开发审查记录。该版仍待完成与实机验证。

### V100 群拍无预设稳定版

- [V100 R5 五卡口](V100/stable/)按机身卡口选择 BIN，支持 All-Shoot 群拍。

点开相应文件，使用 GitHub 的 **Download raw file** 下载 BIN。用 **Godox G3 V1.1 或更高版本**刷写。V100 要按机身卡口选文件。iT32 可在关机时按住 SET 再连接 USB。原厂固件和升级工具见 [iT32 固件页](https://godox.com/firmware-flash/)、[V100 支持页](https://www.godox.com/product-b/Flash/V100.html)和 [Godox G3 下载页](https://www.godox.com/firmware-launcher-installers/)。

本页为改版固件。文件名及设备显示版本号沿用原厂版本，可用以下校验值区分。未逐一卡口实测的操作以相应版本的验证说明为准。

<details>
<summary>固件 SHA-256</summary>

```text
83dea529ce246bf2131b61546b30948febf0a1ccbbe8b980d50f504ec89ff642  iT32/iT32_V1.18.bin
af5ab67130d8d7362c0798ed673647faf7a15f3a031e2bfaa26926b52f460046  V100/V100C_V1.11.bin
c3e6a481f108f6676f88e5ea5ffb7e7a65d11350014d355b723ec435137e74bf  V100/V100N_V1.05.bin
549ef2dc80f23fb4e8457a5cc86548b1178e97ea0ed7eafabef4bf9795476c9b  V100/V100S_V1.06.bin
687c0d11487b2a2a8a667554a82892465f0a42c84b69bb25489ab5fc22058c58  V100/V100F_V1.03.bin
bba6c4ad5b88ec52c5e57b6d1a671fcdd1d55059959982ab92ef3c2fb120fe63  V100/V100O_V1.04.bin
```

</details>
