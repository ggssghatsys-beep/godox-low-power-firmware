# Multi R41 正式版 · iT32、iT32R 和 V100 五卡口

这是非官方通用改版固件。已收到实机验证反馈，具体机型、机身和底座组合未逐一列明。禁止商业使用，包括收费分发、代刷、捆绑销售和付费下载。

## 相比 R40 的变化

- **iT32、iT32R** 在机顶和无线从属模式下，从下拉灯泡或 MENU → SET 进入造型灯后，拨轮和触摸由原厂控件处理。关灯时操作拨轮或横拖不再误改亮度，主控分组入口保留。
- **两款 iT32 配尼康 X5N** 调整了半按快门和摘装重连时的唤醒处理。配套固件模拟中，原先可能漏掉的首次半按可重新唤醒灯屏。
- **V100 五款** 在单灯和无线从灯模式下，侧滑九宫格底排中间的灯泡可直接打开造型灯面板。点按灯泡，或用拨轮选中后按 SET，再用左下角开关和底部滑条调光。原有下拉入口和主控分组页保留。

## 按型号选包

七件 BIN 均与公开 R40 不同，文件名和基础版本号沿用原名。请用 [SHA-256 清单](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r41-20261227/SHA256SUMS.txt) 区分。V100 已装同一散列的固件就无需重刷。

| 机型 | 基础版本 | 下载 |
| --- | --- | --- |
| 普通 iT32 | V1.18 | [iT32-Multi.zip](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r41-20261227/iT32-Multi.zip) |
| iT32R 圆头 | V1.02 | [iT32R-X5-Multi.zip](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r41-20261227/iT32R-X5-Multi.zip) |
| V100 五卡口 | C 佳能 V1.11、F 富士 V1.03、N 尼康 V1.05、O OM SYSTEM／松下 V1.04、S 索尼 V1.06 | [五卡口合集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r41-20261227/V100-Multi.zip) 或下方单卡口 ZIP |

## 安装与核验

1. 保存原配固件和设置，按灯身完整型号选择。iT32 与 iT32R 不可互刷，V100 必须匹配卡口。在解压目录执行 `shasum -a 256 -c SHA256SUMS.txt`，Windows 可用 `Get-FileHash -Algorithm SHA256 *.bin` 对照包内清单。
2. 按对应机型的[神牛 G3 流程](https://www.godox.com.cn/firmware-G3/)更新。普通 iT32 关机装好 X5N，长按灯体电源开机，设备判定需要时自动同步底座。记录热靴升级提示，完成后重启并分别查看「设备信息」和「引闪器信息」。同号不保证重写，灯体更新成功也不能单独证明底座已同步。不要强刷或混用新旧配套。
3. 熄屏后先半按一次，再完全松开并重新半按。若一直按到熄屏，松开过短可能不被识别，V100N 模拟中仍有重按不亮的情况。X5F 直插及佳能 R8 分离不闪均未证实解决。
4. 回退优先使用自己保存的原配整件，原先使用 R40 可取[旧版文件和校验表](https://github.com/ggssghatsys-beep/godox-low-power-firmware/tree/225106bdb90bd833c5e087a98b4c7175e1ef245f/releases/multi-link-r40-20261222)。仅在工具允许时操作，灯体回退不保证底座跟随。

本次提供固件成品。仓内构建源码仍对应上版，不能用于复现 R41。
