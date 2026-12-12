# 普通版 iT32 V1.18 主控与 X5 节电版

主控模式自动使用空闲优化。主控本身不接收 S1/S2；当光控设置和监听均关闭时，固件缩短拨轮定时中断的空闲处理。每次浅睡前仍检查活动外设时钟、定时器、中断和任务状态。USB 充电时照常熄屏，自动关机暂缓；拔线后重新按菜单档位计时。

机顶使用已识别 X5、普通 TTL 或 M 时，灯已就绪则保持 CPU 和快门中断运行，减少读取任务标志的次数。尼康 X5N 和索尼 X5S 在回电未就绪且热靴空闲时还可浅睡。片选、半帧、测光、有效光控或保护条件不满足时，固件回到原来的监听路径。未挂接 X5 的机顶与接收中断就绪的无线从属也可以在前台任务之间浅睡。

[固件与中文手册](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-mounted-idle) · [主控调度](it32-mounted-idle/master.S) · [拨轮定时中断](it32-mounted-idle/sender.S) · [已挂接 X5](it32-mounted-idle/mounted.S) · [机顶和从属浅睡](it32-shallow-idle/idle.S) · [界面及内存优化](it32-performance/ui.c)

## 测试结果

固定 40 次 TIM4 和 200 次 TIM6 中断时，无光控主控的调度指令在界面性能候选、上一版浅睡候选和本版分别为 **13,320、17,176、12,434**。三版均从 WFI 唤醒 240 次。本版只在通用寄存器中保留外设地址，每次空闲重入都会重新读取全部 12 个必要的硬件寄存器。另一组同一 MCU 的无线服务回放执行 2,000 次 TIM6 中断，中断指令从 194,000 降至 146,000。首个 TEST、快门、四组调值和定时同步的发送内容及顺序通过对照。[三版调度数据](evidence/power-results.json) · [拨轮与无线结果](evidence/sender-results.json)

| 已挂 X5 的机顶工况 | 上一版浅睡候选 | 本版 |
|---|---:|---:|
| 尼康或索尼，回电未就绪，固定中断日历 | 0 个休眠时隙 | 195,426 / 331,776 个模型时隙 |
| 灯已就绪，同一日历的空闲任务标志读取 | 102,515 次 | 23,635 次 |
| 灯已就绪，快速任务至入口的最坏等待 | 11 条指令 | 20 条指令 |

已就绪时 CPU 持续运行，硬件中断可立即抢占轮询。上述六类已识别品牌路径覆盖 48 组 B0/B6 首帧和 196 个直接同步用例。另在就绪轮询的每个指令位置注入临界 PB15 脉冲，尼康用例的拒绝／触发边界和 PA0 输出与基线一致。普通前台任务额外等待的上限与快门硬件中断分别计量。[挂靴回放](evidence/mounted-results.json) · [无线从属首包及连续接收](evidence/radio-results.json)

菜单关闭自动关机、30、60、90、120 分钟、充电保护、S1/S2 预闪过滤、快门／触屏／按键唤屏及深待机绿灯均有固件回放。菜单设为 120 分钟时，两份镜像各连续执行 363,000 个 20 ms 充电时片，121 分钟后拔线，计时重新开始。[功能回归](evidence/regressions.log) · [充电长测](evidence/usb-endurance.log)

指令、SRAM 读取次数和模型休眠时隙均来自仿真。浅睡还取决于本机时钟寄存器，例如 AHB1 的运行位 20 已开而相应睡眠时钟位关闭时，固件会继续轮询。整机电流、续航及实际快门至出光时延需实机测量。

## 从上一公开版重建

需要 Python 3 和 Zig 0.16.0。脚本默认调用 PATH 中的 `zig`，也可以用 `IT32_ZIG` 指定可执行文件路径。在仓库根目录或本版源码压缩包的解压根目录运行。基线固件由上一版正式发布提供。

```sh
work=$(mktemp -d)
src=iT32/source/mounted-idle
curl -fL https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/it32-v1.18-charge-standby/iT32_V1.18.bin -o "$work/base.bin"
python3 -B "$src/build.py" --base "$work/base.bin" --output "$work/final/iT32_V1.18.bin" --stages "$work/stages"
(cd "$work/final" && shasum -a 256 -c SHA256SUMS.txt)
```

| 构建阶段 | SHA-256 |
|---|---|
| 上一公开 USB 充电与光控待机修正版 | `981d85a4af39dcb90b91acc4e663b84720a33191a8d8cb0e6c691d4b49286cbe` |
| 界面、内存及前台优化 | `b72f78b7ed6441486b3202fb4c1141e16cba399531db930211b8c0974bfe192e` |
| 机顶与无线从属浅睡 | `69df9e6e13b921dd381689a05bbcde4714c685b5bcfa21cf2d106be20c45c29e` |
| 本版 | `97927a1d7dcffc2397424aa8a5855473ff88023262bd9841a874459215e1d2bb` |

构建依次检查三阶段的输入和输出哈希。固件包为 921,640 字节，内嵌 X5 固件与上版逐字节一致。机顶和主控新增空闲分支不分配常驻 RAM。

## 复跑功耗代理及无线接收测试

在安装了 Unicorn 2.1.4 和 Capstone 5.0.9 的 Python 环境中，继续使用上面的 `work` 和 `src`。两个脚本会写出可与 `evidence/` 对比的 JSON。

```sh
python3 -B "$src/it32-mounted-idle/bench_power.py" --stages "$work/stages" --output "$work/power.json"
python3 -B "$src/it32-shallow-idle/bench_radio.py" --baseline "$work/stages/it32-performance/candidate/iT32_V1.18.bin" --candidate "$work/final/iT32_V1.18.bin" --output "$work/radio.json"
cmp "$work/power.json" "$src/evidence/power-results.json"
cmp "$work/radio.json" "$src/evidence/radio-results.json"
```
