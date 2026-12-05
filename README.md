# Godox iT32 与 V100 改版固件

常规手动功率最低可调至 **1/1024**，无线主控和被控均支持 **A–F、0–9**。iT32 版本会在正常关机时保存主控组的设置。V100 版本精简了主控界面的内存占用，并修复了短按 SET 退出编辑和退出 ZOOM 后无法选择新增组的问题。

## 下载

| 文件夹 | 适用机型 | 固件 |
| --- | --- | --- |
| [iT32](iT32/) | iT32 普通版，支持 X5 C、Cm、N、S、F、O、L | [V1.18](iT32/iT32_V1.18.bin) · [对应源码](iT32/source/) |
| [V100](V100/) | V100 C（Canon） | [V1.11](V100/V100C_V1.11.bin) |
| [V100](V100/) | V100 N（Nikon） | [V1.05](V100/V100N_V1.05.bin) |
| [V100](V100/) | V100 S（Sony） | [V1.06](V100/V100S_V1.06.bin) |
| [V100](V100/) | V100 F（Fujifilm） | [V1.03](V100/V100F_V1.03.bin) |
| [V100](V100/) | V100 O（OM SYSTEM／Panasonic） | [V1.04](V100/V100O_V1.04.bin) |

iT32 V1.18 常规版基于五卡口 1/1024 正式候选。佳能 X5C/Cm 的主控列表现已补齐 E、F 和 0–9。佳能主控为 A～F、0～9。尼康、索尼、富士、OM 和徕卡布局另有本机 M。原厂组保留各自的 TTL 选项，新增组提供手动与关闭。软件仿真已核对各卡口列表和发包。

佳能 X5C/Cm 的单灯机顶 M（Wi-Off）现已适配 1/1024 热靴回写。若灯体手动功率已低于 1/512，半按期间收到旧的 1/512 值时保留灯体档位。需要主动改回 1/512 时，可在灯体上调节。已在固件仿真中检查无线主控 Gr 和 TTL 指令路径。

iT32 V1.18 预设调用已修复。无论群拍开启或关闭，点 Go 都会恢复灯组设置并在无线就绪时同步。原有预设可继续使用，遇到异常的新增组记录时按关闭处理，其余组仍会恢复。

点开相应文件，使用 GitHub 的 **Download raw file** 下载 BIN。用 **Godox G3 V1.1 或更高版本**刷写。V100 要按机身卡口选文件。iT32 可在关机时按住 SET 再连接 USB。原厂固件和升级工具见 [iT32 固件页](https://godox.com/firmware-flash/)、[V100 支持页](https://www.godox.com/product-b/Flash/V100.html)和 [Godox G3 下载页](https://www.godox.com/firmware-launcher-installers/)。

本页为改版固件。文件名及设备显示版本号沿用原厂版本，可用以下校验值区分。软件仿真已核对相关操作，实际刷写与各卡口的拍摄表现仍需实机验证。

<details>
<summary>固件 SHA-256</summary>

```text
9d4f97d13b800c192f454c015ce9a79692b96384ba0a464fdb7ec8d98f4d6fd8  iT32/iT32_V1.18.bin
2c13b9dc3e4e487bd31696c99436c3b22e52b0b318c346ec1e7a6888ea6e0321  V100/V100C_V1.11.bin
f4136cedc0b3fb0cc0faa48b0a0560b26e71dc7663c4d4c5a5b19cf97c67c092  V100/V100N_V1.05.bin
12a3e4934e54f84f4b53beff97a1daefe60a902309f92dda4e4873bb98d66d0c  V100/V100S_V1.06.bin
495177170cbdd9d9417f84529e6e386af369d2a510d6b95781c91986ee71126c  V100/V100F_V1.03.bin
8088e604548b55c03c5501976aa163788e3f50e5935aec3e3483758360b3e524  V100/V100O_V1.04.bin
```

</details>
