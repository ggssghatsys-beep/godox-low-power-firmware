# Multi R42 · iT32 和 iT32R 摘下转从属

本版为非官方改版固件。R42 的变化已做固件仿真，尚未实机验证接触时序、无线收发和出光。仓内构建源码仍对应 R40，不能直接复现 R42。禁止商业使用，包括收费分发、代刷、捆绑销售和付费下载。

## 相比 R41 的变化

- **Gr 主控摘下转从属**。当 A 组开启、设为手动 M 且功率有效，灯体实际摘下并转入 A 组从属时，沿用当前 A 组功率。例如 A 组设为 1/32，摘下后就接着用 1/32。佳能、尼康、索尼和徕卡卡口也不再取上次从属功率。A 组关闭、设为 TTL、接收其他组或只在菜单切换时不适用。
- **单灯 M 摘下**。从灯体检测到接触丢失到确认分离之间，底座最后一帧 TTL 指令可能使灯跳到 TTL。R42 在确认分离时恢复此前的 M 和功率。若恰在这段时间主动切 TTL，也可能保留 M。此前已经生效的 TTL 不受这项处理影响。
- **X5F 和 X5O**。这两个底座的内嵌程序调整了分离时的手动功率交接，X5F 还调整了接触抖动时的处理。其他底座程序沿用 R41。摘下后收到有效无线 TTL 指令仍会切档，需要时可快速双击灯屏中央数值切回 M。

## 按型号下载

**只有 iT32 和 iT32R 更新，二者不可互刷。** V100 五卡口沿用 R41 原件，已经安装对应 R41 的用户无需重刷。基础版本号和文件名不变，请用 [SHA-256 清单](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r42-20261227/SHA256SUMS.txt) 区分。

| 机型 | 基础版本 | 固件包 |
| --- | --- | --- |
| 普通 iT32 | V1.18 | [iT32-Multi.zip](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r42-20261227/iT32-Multi.zip) |
| 圆头 iT32R | V1.02 | [iT32R-X5-Multi.zip](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r42-20261227/iT32R-X5-Multi.zip) |
| V100 五卡口 | C 佳能 V1.11、F 富士 V1.03、N 尼康 V1.05、O OM SYSTEM／松下 V1.04、S 索尼 V1.06 | [五卡口合集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r42-20261227/V100-Multi.zip) 或各卡口 R41 单包 |

## 安装和回退

解压 ZIP 后，在包内目录执行 `shasum -a 256 -c SHA256SUMS.txt`，Windows 可用 `Get-FileHash -Algorithm SHA256 *.bin` 对照包内清单。

先备份原配固件和设置。按对应型号的[神牛 G3 流程](https://www.godox.com.cn/firmware-G3/)更新，分别核对灯体和底座的版本及升级提示。同号不保证重写，灯体更新或回退成功也不能单独证明底座已同步。不要强刷或混用不同型号的文件。回退可选自己保存的整件或 [R41 同型号固件](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r41-20261227)，仅在工具允许时操作。

本次未证实解决 X5F 直插异常或佳能 R8 分离不闪。
