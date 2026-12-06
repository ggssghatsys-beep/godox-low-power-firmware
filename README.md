# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | iT32 V1.18 主控组循环拨轮版，支持 X5 C、Cm、N、S、F、O、L | [下载 ZIP](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-group-ring) · [BIN](iT32/iT32_V1.18.bin) · [对应源码](iT32/source/) |
| [V100](V100/) | V100 C（Canon） | [V1.11](V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V1.05](V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony） | [V1.06](V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V1.03 热靴功率测试](V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V1.04](V100/V100O_V1.04.bin) |

V100 文件夹已更新为 R5 测试版 10。五个卡口均可下载，对应的 [版本说明](V100/README.md) 和 [构建源码](V100/source/) 也在该目录。已逐卡口复建并核对发布文件，测试版 10 的操作验证来自固件仿真。

iT32 V1.18 支持在无线主控列表中用拨轮和触屏双向循环切组。慢拨每格切一组，跨出当前可见区域时平滑滚动。快拨每次采样最多切三组。黄色选框部分可见时仍可调光，整格离屏后再拨轮会退出调光并继续切组。相关操作已通过离线仿真，实机手感待验证。

### V100 群拍无预设稳定版

- [V100 R5 五卡口](V100/stable/)按机身卡口选择 BIN，支持 All-Shoot 群拍。

点开相应文件，使用 GitHub 的 **Download raw file** 下载 BIN。用 **Godox G3 V1.1 或更高版本**刷写。V100 要按机身卡口选文件。iT32 可在关机时按住 SET 再连接 USB。原厂固件和升级工具见 [iT32 固件页](https://godox.com/firmware-flash/)、[V100 支持页](https://www.godox.com/product-b/Flash/V100.html)和 [Godox G3 下载页](https://www.godox.com/firmware-launcher-installers/)。

本页为改版固件。文件名及设备显示版本号沿用原厂版本，可用以下校验值区分。软件仿真已核对相关操作，实际刷写与各卡口的拍摄表现仍需实机验证。

<details>
<summary>固件 SHA-256</summary>

```text
650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb  iT32/iT32_V1.18.bin
af5ab67130d8d7362c0798ed673647faf7a15f3a031e2bfaa26926b52f460046  V100/V100C_V1.11.bin
c3e6a481f108f6676f88e5ea5ffb7e7a65d11350014d355b723ec435137e74bf  V100/V100N_V1.05.bin
e822e4108ecf8ce99341c16334aeb591b54b37f2dcf2f2bd76e9dc957231da67  V100/V100S_V1.06.bin
188b3adea4b9dbb63f6f84122c5867eeac180c1ae5fd4dcf843893f76efe1ef4  V100/V100F_V1.03.bin
bba6c4ad5b88ec52c5e57b6d1a671fcdd1d55059959982ab92ef3c2fb120fe63  V100/V100O_V1.04.bin
```

</details>
