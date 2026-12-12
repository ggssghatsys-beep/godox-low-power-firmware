# V100 RC9 五卡口阶段候选

**历史版本。** 下表的固件、校验值与实机记录对应原 RC9 阶段候选。当前五口下载已更新至主控导航性能预览。[当前固件与验证范围](../rc9-navigation-preview/) · [当前源码与回放](../../source/rc9-navigation-preview/)

[GitHub Release](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc9-preview) · [五口固件合集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100-RC9-preview-five-mount.zip) · [源码压缩包](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100-RC9-preview-source.zip) · [源码与复建](../../source/rc9-preview/) · [SHA-256](SHA256SUMS.txt)

按灯体卡口选择 BIN，使用原厂 Godox G3。设备显示的版本号沿用原厂版本。

| 卡口 | 固件 | 验证 |
| --- | --- | --- |
| C · Canon | [V100C_V1.11.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100C_V1.11.bin) | 固件仿真与原生 LCD 回放 |
| N · Nikon | [V100N_V1.05.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100N_V1.05.bin) | 用户实机确认 |
| S · Sony | [V100S_V1.06.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100S_V1.06.bin) | 固件仿真与原生 LCD 回放 |
| F · Fujifilm | [V100F_V1.03.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100F_V1.03.bin) | 固件仿真与原生 LCD 回放 |
| O · OM SYSTEM／Panasonic | [V100O_V1.04.bin](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-preview/V100O_V1.04.bin) | 固件仿真与原生 LCD 回放 |

## 这批的内容

- 五口包含 V100N RC9 对应的联调选组、大字功率和造型灯界面。C、S、F、O 的联调画面与 N 口在中英文回放中逐像素一致。造型灯快选页也一致。C 口在功率页保持本机 M 行禁用，S、F、O 功率画面在相同设置下与 N 口一致。
- 造型灯共用 26 px 正文字形并补齐百分号与翻页字符。选灯、联调、造型灯共享初始化；C、S、F、O 使用经过像素核对的无损字形重排。联调回放覆盖上限、Apply、返回、暂存和恢复。
- 其它四口包含 3×3 抽屉、主控高亮、逐组 Zoom 和新版 TTL 发射文案。主控选「Godox协议」或「精准线性协议」，从灯仍可选「TTL 接收 Auto」或「TTL 接收 OEM」。
- N 口使用用户实测确认的原始 RC9 成品。S 口保留 M256-test1 半按快门改动，101 档原生功率状态回放通过。

C、S、F、O 的预设、步长等页面仍待逐项对照 N 口。四口的实机刷写及机身联测待确认。
