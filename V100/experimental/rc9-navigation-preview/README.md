# V100 RC9 五卡口主控导航修复预览版

本版修复主控模式下从聚合菜单、联调、焦距等页面短按实体开机键返回时的卡死，缩短右滑菜单的等待时间。主控左下角可直接进入分组变焦，焦距与主控之间可双向滑动。C 口同时修复了变焦入口覆盖造型灯页面代码的问题。

按灯体卡口选择一个 BIN。文件名和设备显示版本沿用原厂编号，可用 SHA-256 核对本次更新。[五卡口固件合集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100-RC9-navigation-five-mount.zip) · [源码和测试记录](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100-RC9-navigation-source-tests.zip) · [校验值](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/SHA256SUMS.txt)

| 卡口 | 固件下载 |
| --- | --- |
| Canon (C) | [V100C_V1.11.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100C_V1.11.bin) |
| Nikon (N) | [V100N_V1.05.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100N_V1.05.bin) |
| Sony (S) | [V100S_V1.06.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100S_V1.06.bin) |
| Fujifilm (F) | [V100F_V1.03.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100F_V1.03.bin) |
| OM SYSTEM／Panasonic (O) | [V100O_V1.04.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100O_V1.04.bin) |

## 验证范围

- N 口从 12 类界面完成 20 次短按返回，两种按键时序共完成 30 轮交叠输入，累计检查 1,065 次自然整屏刷新。右滑聚合菜单后输入解锁从 800–816 毫秒缩短至 80–85 毫秒。
- C、F、S、O 口分别从 12 个子页做了中英文短按返回，每口另完成 30 次按键和滑动交叠测试。C 口无线设置和造型灯页面均做了中英文画面对照。
- 以上结果来自固件仿真。本次修复的真机响应和电池电流仍待测量。

[完整测试说明](validation.md) · [构建源码](../../source/rc9-navigation-preview/) · [GitHub Release](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc9-navigation-preview)
