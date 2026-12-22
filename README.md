# Godox iT32、iT32R 与 V100 改版固件

## **禁止一切商业性行为，包括但不限于收费分发、收费安装或代刷、捆绑销售、付费下载，以及利用本项目固件、源码或其修改版本提供任何收费服务或牟利。**

## 本次更新 · 全系 Multi R40

仓库内七份 BIN 与[校验表](SHA256SUMS.txt)已同步。iT32 和 iT32R 的 Multi 功率轮、次数和频率调节页、机顶与从属的长分母微调显示改用原厂 33 px 数字，中文抽屉仍为 30 px 粗体；已修复 Gr 拖动取消后无法再点按、间隔约 4 秒的两次点击被误认成双击，并补齐主控试闪组范围守卫、消除菜单抬手重复刷新。V100 五卡口修复了预设焦距越界、列表底部分隔带误触，将 LTDC 刷新超时计数迁出 `LinkEdits` 复写区并在主控与联调页共用 `ltdc_complete()`，同时隔离锁屏下的触屏与编码器分支。R40 新增索尼 MI 热靴 1/10 档功率回传钳位（iT32/iT32R X5S 与 V100S 子 MCU 均通过 1,908 项断言）、修复 `rslots.h` 预设保存未初始化栈 UB、完成全系第四轮 Flash 精简与第五轮模块化架构重构（`build_master.py` / `panel.c` / `live.c` 模块化拆分、`flash_math.h` 公共协议层、V100 `read_input` 与 iT32 `liveTouch` 拆分）。全系 7 固件已通过 `verify_master.py` 与全部 23 组 Unicorn 离线回归；实体屏幕快滚与刷新时序、连闪、无线传输、Flash 掉电预设写入和触控仍待实机验证。

- 群拍选灯时，iT32 和 iT32R 取消 A 并保留 B 会立即将 A 的关闭命令加入队列。联调对全部组应用调整后，取消最后一个勾选或退出会恢复实际临时关闭的组。快速重进仍会保留待恢复记录。群拍载入或清空 Multi 预设时只同步有变化的无线组。单人模式保留全组同步。
- V100 五卡口恢复 Multi 预设时同步仅开关变化的无线组。按 SET 切换功率和参数页后，抬手再拖动才会调节新页面的参数。联调右缘仍可点选或左滑退出，超出点按范围再折返不会误选参数。
- iT32 / iT32R 的 Multi 从属续闪检查当前接收组。机顶与从属短按 SET 依次选择功率、次数、频率，拨轮调节白框内的值。
- iT32 / iT32R 的 Multi 主控点组标打开分组显示，从左缘向右滑或点菜单「选灯」进入独立试闪，从右缘向左滑进入焦距。下拉点「联调」进入选组，上滑调值，再上滑退出。中文抽屉「步长」仍在第六排首格。
- V100 五卡口同步更新了 Multi 选灯与联调、功率显示、焦距返回和快速滚动刷新。

## 最新固件下载

**iT32 与 iT32R 不可互刷。** iT32R 仅更新 X5 联动版。V100 请按卡口选择。建议先下载 ZIP，解压后核对固件校验值。

| 机型与说明 | 当前正式版 | 固件包 | 直接下载 |
| --- | --- | --- | --- |
| [iT32 普通版 · X5 联动](iT32/) | V1.18 · Multi R40 + TTL 1210 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/iT32-Multi.zip) | [iT32_V1.18.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/iT32_V1.18.bin) |
| [iT32R · X5 联动](iT32R/) | V1.02 · Multi R40 + TTL 1210 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/iT32R-X5-Multi.zip) | [iT32R_V1.02.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/iT32R_V1.02.bin) |
| [V100S · 索尼](V100/) | V1.06 · Multi UI R40 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100S-V1.06-Multi-UI-R40.zip) | [V100S_V1.06.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100S_V1.06.bin) |
| [V100C · 佳能](V100/) | V1.11 · Multi UI R40 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100C-V1.11-Multi-UI-R40.zip) | [V100C_V1.11.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100C_V1.11.bin) |
| [V100F · 富士](V100/) | V1.03 · Multi UI R40 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100F-V1.03-Multi-UI-R40.zip) | [V100F_V1.03.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100F_V1.03.bin) |
| [V100N · 尼康](V100/) | V1.05 · Multi UI R40 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100N-V1.05-Multi-UI-R40.zip) | [V100N_V1.05.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100N_V1.05.bin) |
| [V100O · OM SYSTEM／松下](V100/) | V1.04 · Multi UI R40 | [下载 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100O-V1.04-Multi-UI-R40.zip) | [V100O_V1.04.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100O_V1.04.bin) |

[普通 iT32](iT32/)（[说明书](docs/iT32-使用说明书.md)） · [iT32R 联动版](iT32R/)（[说明书](docs/iT32R-使用说明书.md)） · [V100 五卡口](V100/)（[说明书](docs/V100-使用说明书.md)） · [界面图集](screens/) · [源码与重建](sony-zh/master-ui/) · [固件校验](SHA256SUMS.txt)

**12 月 22 日 · 全系 7 固件 · Multi R40**　[发布说明](https://github.com/ggssghatsys-beep/godox-low-power-firmware/tree/main/releases/multi-link-r40-20261222) · [V100 五卡口合集](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100-Multi.zip) · [R40 附件校验](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/SHA256SUMS.txt) · [R36 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r36-20261218) · [R35 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r35-20261218) · [R11 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r11-20261216) · [R10 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r10-20261216) · [R9 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r9-20261216) · [R8 归档](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r8-20261216) · [普通款中文手册](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/iT32-Manual.html) · [界面预览](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Preview.html)

## 历史更新 · iT32 / iT32R & V100 五卡口 Multi R37

全面打磨 **全系 7 固件（iT32 / iT32R / V100 C·F·N·O·S）** 在 Gr 与 Multi 模式间的页面切换、手势、抽屉定位、滚动流畅度、卡片亮度及分组隐藏恢复一致性：

- **iT32 / iT32R 菜单、手势与分组显示体验升级**：
  - **消除菜单呼出先在顶部再跳至中间**：触屏下拉、MENU 键呼出及关闭子页均提前将抽屉定位至中间行（`scroll_y = 162`），移除 iT32R 多处回顶重置，首帧即对准中间区域；同步修复 iT32R 宾得抽屉编码器滚屏裁剪。
  - **主控菜单新增独立「选灯 / Pick」按钮，`Step` 原样下移至下一排首格**：主控下拉菜单第 5 排右格改为 30px 粗体 **「选灯」**（英文 `"Pick"`，Gr 进选灯、Multi 进联调选灯），`Step`（`0.1/0.3`）完整下移至第 6 排第 1 格并支持触控与编码器导航；同时理顺主界面左侧手势，Gr 与 Multi 下**点按左侧组标稳定开「分组显示」**、**清晰左缘右滑快捷开「选灯」**（防穿透），并修复造型灯返回误触发 Gr 双击的问题。
  - **「分组显示」虚拟关闭（假关）+ 恢复原开启状态、原参数与原位置（掉电保留）**：隐藏组别时自动保存其隐藏前 Gr 模式（TTL/M/OFF）、Multi 开启位、原参数及位置后再静音置 OFF；重新勾选显示（含重启冷启动后）自动恢复原开启状态、原参数并回到记忆位置（Sector 2 `0x0800A800..0x0800AFFF` 扩展记录，兼容旧 `A5` 记录，加载预设自动同步）。
  - **消除联调/子页回主控先闪 `M/A/B` + 补齐右缘左滑退出**：从联调、选灯、预设、造型灯、设置返回主控首帧即呈现原组别（如 `1/2/3`）；Multi 联调（`PICK/VALUE`）与 Gr 联调均支持右缘左滑直接返回主控。
- **V100 五卡口（C / F / N / O / S）滚动、配色、手势与过渡帧全面对齐**：
  - **修复 Multi 主控快速上下滚动黑区闪烁**：在 `flush()` 前后加入原子关中断重臂序列（`cpsid i` → 置 `flushing / flushing_last` → `flush()` → `cpsie i`），消除 60 Hz LTDC 行中断与软件渲染窗口竞态引起的前后台缓冲撕裂；同步补齐 `sync_ring()` 溢出归一化并屏蔽 Multi 下原生 250 ms 吸附定时器干扰。
  - **统一 Multi 与 Gr 卡片亮度**：Multi 主控功率条空槽与 LINK 卡片统一回 `0x2945`，OFF 组标对齐 `0x4208`，LINK 禁用标签提亮至 `0x94b2`，分隔黑缝缩窄至 `2 px`。
  - **补齐 Multi / Gr 联调及次数频率页右缘左滑回主控**：Multi LINK 三态（`PICK / VALUE / PARAM`）、Gr LINK 及次数/频率页均支持右缘左滑直接返回主控并消除边缘按压高亮闪烁。
  - **消除返回主控闪 `M/A/B` 与锁屏/抽屉/Zoom 一致性修复**：放开过渡期首帧环形排布并修复 V100C（`SHIFT=0`）Gr Zoom 返回错组问题；修复 Multi 锁屏漏出底层 Gr 绿色行（保留原生半透明锁屏覆盖层）、Gr 拉抽屉顶栏裁剪、预设标题延迟及 Multi Zoom 72 px 黑边。
- **All-Shoot（群拍）零非主动 RF 补强**：消除 iT32 冷启动 Multi 批量同步及 V100 退场附带广播时序窗口，确保群拍开启时进出 Multi 非主动 RF 包均为 **0**。

R37 全部 7 款固件经连续两次独立 clean build 逐字节一致，通过 `verify_master.py`、4 份 `SHA256SUMS.txt`、5 套核心回归脚本（含 V100 五卡口 610 帧检查）及全系 Gr/Multi 一致性交叉审计矩阵（以上均为 **Unicorn 仿真与帧缓冲核对通过**；物理 LTDC 扫描时序、实机闪光连闪、2.4GHz 群拍空口与实机掉电持久化仍需真机刷写确认）。

## 历史更新 · iT32 / iT32R & V100 五卡口 Multi R36

集中修复 **V100 五卡口** 在 Multi 模式下的下拉菜单黑屏、焦距页切模式、联调 UI 一致性、3×3 菜单退出闪屏和试闪仅闪 1 次问题，补齐 **全系 7 固件** 从属/机顶 Multi 小数档（`+0.x`）显示，并统一 **单人模式 vs 群拍（All-Shoot）** 下的 Multi 无线防干扰同步策略：

- **V100 五卡口（C / F / N / O / S）交互、UI 与试闪修复**：
  - **修复下拉菜单拖拽过程黑屏**：拖拽拉出顶部下拉菜单时内容实时可见，无需松手才显示。
  - **修复焦距页下拉菜单无法切入/切出 Multi**：在焦距页展开下拉菜单时正常放行抽屉事件，切换 `Gr ↔ Multi` 时自动干净退出焦距页。
  - **Multi 联调（LINK）页面 1:1 对齐原生 Gr 联调**：统一深色圆角卡片与边框配色，重构选组页（左上返回图标 + 底部 `功率 / 清除`）、调值页（顶栏返回 / 参数胶囊 `功率·次数·频率·焦距` / 复位、`全部 / 选组`、居中偏移 + `应用`、底部 `- / +`）及 2×2 参数选择卡片。
  - **消除从 3×3 横向菜单退出时满屏 `1/1` 闪现**：退出 3×3 菜单首帧即刻绘制 Multi 主控画面（0 帧 `1/1` 闪现、0 残角泄露）。
  - **修复 V100 Multi 试闪仅闪 1 次**：无论是本机 `M` 还是远端 `A` 等组别，按下 TEST 均按设定的次数与频率完整连闪；同时修复停止本机 `M` 频闪时误发无线终止广播（`0x21`）导致远端组提前中止的问题。
- **全系 7 固件从属（RX）与机顶 Multi 小数档（`+0.x`）完整显示**：
  - **iT32 / iT32R**：补齐从属与机顶 Multi 分数档白色 `+0.x` 小数显示，并向左居中排版，确保 `1/64 +0.7`、`1/512 +0.7`、`1/1024 +0.7` 等高分母档位清晰完整、不碰撞 `+` 号。
  - **V100 五卡口**：补齐 `1/1`～`1/1024`（含锁屏状态）从属与机顶 Multi `+0.x` 小数显示，并严格保持 `10.0` 数值模式（如 `4.7`）原生显示不变。
- **全系 7 固件统一「单人 vs 群拍」Multi 无线防干扰同步**：
  - **单人模式（群拍关）**：切入 Multi 时同步全部 16 组（含未开组下发 `OFF`，防止残留 Gr 从灯误闪）；在 Multi 下调节或开关任意组时，先定向单播该组切入 Multi（`0xB1 = 2`）再下发功率/OFF，可即时接管仍处于 Gr 模式或后开机的从灯；切回 Gr 时正常恢复 Gr。
  - **群拍模式（群拍开）**：切入 Multi、切换频道或全同步/切回 Gr 时**不发全组广播、不扫未动组别**（0 unsolicited RF 包），避免干扰同场其他摄影师的从灯；仅在手动调节或开关某个特定组别时，向该组发送定向单播切入 Multi + 功率/OFF。

R36 全部 7 款固件均通过 `verify_master.py`、SHA-256 独立重建核对，前期 6 项修复通过全部 10 项核心回归测试与渲染截图核查，最终 7 固件通过单人/群拍 RF 与从灯端到端专项校验（以上均为 **Unicorn 仿真通过**；实机触控手感、实际光学连闪次数、2.4GHz 群拍空口表现与相机联动仍需实机刷写确认）。

## 历史更新 · iT32 / iT32R & V100 五卡口 Multi R35

全面打通 **全系 7 固件（iT32 / iT32R / V100 C·F·N·O·S）** 在频闪（Multi）与分组（Gr）下的无线造型灯控制、试闪安全、预设持久化、滚轮滑动稳定性及中英文 UI 一致性，**零额外静态 RAM**，保留原厂 30×30 抽屉中文字形：

- **全系 7 固件频闪（Multi）模式无线造型灯真发帧与零残发**：
  - 修复此前 `iT32R` 与 `V100` 五卡口在 TX Multi 下打开无线造型灯页但实际发出 0 帧的问题，补齐底层周期发送放行与调度，使全系 7 固件 TX Multi 无线造型灯开关、同步、亮度拖动帧均与 Gr 模式逐字节一致。
  - 补全 `iT32 / iT32R`（含场景销毁）与 `V100`（含全程编码器操作退出）离开造型灯页/切换模式时的队列清零逻辑，退出后 **0 残帧**。
- **全系 7 固件试闪（TEST）`M = OFF` 零预闪与防误闪**：
  - 修复全部 7 固件 Gr 模式下本机 `M = OFF` 按试闪仍触发 TTL 预闪测光的问题（`M = TTL` 正常预闪，`M = M` 正常手动单闪，远端开启组正常引闪）；为 V100 五卡口 Multi 本地引闪增加 `M = OFF (255)` 守卫防止越界读表误闪。
- **V100 五卡口核心稳定性与功能补齐（C / F / N / O / S 严格同步）**：
  - **修复拨盘快滚与连续滑动部分组别不显示 / 黑屏**：移除 `gr_place_rows()` 首行快返、提前至 LVGL 渲染前执行行排布，并增加连续多圈滚动的 `int16_t` 整圈防溢出归一化（同步重基准活跃滚动动画）。
  - **新增 V100 Multi 频闪预设完整持久化支持**：基于原厂 8 槽位 `VPM2` 日志扩展区实现功率、次数、频率、开关与变焦的保存、覆盖、应用、清空、删除与冷启动恢复（兼容旧 Gr 存档，零额外静态 RAM；注意含 Multi 扩展的新日志若降级旧版固件可能回退至更早快照，降级前建议记录参数）。
  - **锁屏、过渡帧与手势修复**：修复 Multi 锁屏触摸穿透（完整保留原生 SET 长按解锁）；修复 Gr 过渡帧行数组越界读与 Multi 进 3×3 宫格返回列表跳飞；修复 `LINK` 联调页 CCM 复用冲突（无 72px 右移、取消退出保留 C 组次数）；修复 Gr 倒数第二组进变焦第三行空黑、V100N 底部右缘左滑进变焦、极左变焦点击及 156px 橙色按压框对齐；修复中文预设页“数/确/取/消”粗细混用。
- **iT32 / iT32R 交互与内存稳定性修复**：
  - **修复 `iT32R` 混合进出抽屉触发 LVGL 堆断言死机**：将原生样式过渡 640 B 临时块迁至动态栈（96 轮 / 576 次混合子页压测 0 断言）。
  - **分离左边缘右滑与点左侧组标手势**：Gr 左边缘右滑恢复父固件“选灯闪光”（0px 差异），Multi 左边缘右滑进“选灯试闪”（Link PICK），双模式点击左侧组标均稳定呼出“分组显示”。
  - **UI 与状态守卫精修**：统一中英文 Multi 预设保存页“造型灯 / Model”置灰，调整预设顶栏 `Multi / Gr` 角标位置消除英文弹窗标题碰撞，统一抽屉 `Step` 居中与 `群拍` 卡片底色，屏蔽 TX Multi 下灰色同步卡误切 HSS。

全部 7 款固件均通过 `verify_master.py`、全套 10 项核心回归测试（`test_drawer/step/multi/pulse/frames/ttl10/link/it/rx/v.py`）、7 固件 RF/试闪/无线造型灯/堆压测及双路独立交叉复核（以上均为 **Unicorn 仿真通过**；真实光学零预闪、2.4GHz 从灯响应、触屏手感与断电掉电稳定性仍需实机刷写确认）。

## 历史更新 · iT32 / iT32R & V100 五卡口 Multi R11

以 **Gr 分组模式与原生交互** 为基准，全面统一 Multi 频闪与 Gr 分组在菜单返回、焦距手势、滚动区和热区上的操作体验：

- **联调 / 预设退出一律直回主控，支持反复下拉进出**：
  - **iT32 / iT32R**：Multi 联调退出自动收起下拉菜单并直回主控（与 Gr 一致），再次下拉可顺畅反复进联调/菜单。
  - **V100 五卡口**：Gr（顶栏或菜单进联调/预设）与 Multi（菜单进联调）退出均直回主控界面，返回后下拉抽屉与顶栏入口保持畅通；同步统一 Gr 与 Multi 顶栏「步进 / 联调」点击热区。
- **iT32 / iT32R 焦距页与次数/频率页手势统一**：
  - Multi 焦距页进出改用与 Gr 一致的**速度边缘手势**（快滑 `26px / 180ms` 或慢滑 `36px`，右边缘起手区放宽至 `x ≥ 280`），次数/频率页同步补齐左边缘右滑返回。
  - 放行 Multi 焦距页与次数/频率页顶部下拉菜单，修正子页绘制层级避免菜单滑出遮挡；在 Multi 焦距页拉出菜单后直接收起，自动恢复回刚才的焦距页（与 Gr 一致）。
- **iT32 / iT32R Multi 功率页全区域上下滑滚组 + 统一热区**：解除功率页上下滑切组必须在左侧灯组条的限制，支持列表全宽上下滑；Gr、Multi 功率页、Multi 焦距页的左侧快捷选组热区统一为 `x < 48`。
- **V100 Multi 焦距页手感优化**：放宽左滑返回起手区（`x < 40`）并将进/出边缘滑阈值降至 `36px`，Multi 次数/频率页放行顶部下拉菜单。
- **运行效率优化与轻量交互动画（零 LVGL 堆分配）**：
  - **iT32 / iT32R 局部脏矩形刷新**：Multi 功率拖动仅刷新功率区 `(62, 76, 319, 171)`，Multi 焦距拖动仅刷新内容区 `(0, 30, 319, 171)`，并消除焦距页裸按下触发的无效全屏重绘。
  - **V100 防无效重绘**：在 `read_input()` 中按状态快照比对，仅在数值、选组、联调偏移或顶/底栏按压高亮实际变化时才触发 `480×360` 整屏软件重绘，减少拖动手势卡顿。
  - **iT32 / iT32R 功率 ↔ 焦距 128 ms 轻量横滑揭幕动画**：仅在边缘左右滑切换时触发裁剪揭幕过渡，由输入定时器驱动刷新（零堆分配、不触发 LVGL 渲染重入，触碰或下拉抽屉即刻取消），点按与拨轮保持零延迟瞬切。
  - **全系即时按压橙色高亮反馈**：iT32 / iT32R 的 Multi 功率、焦距、次数/频率箭头及联调页按钮，以及 V100 顶栏（`步进`/`联调`）、底栏（`焦距`/`-`/`SET`/`+`/`返回`）与联调页按钮在按下瞬间立即高亮，抬手恢复。
  - **iT32 / iT32R 物理按键盲操与极值灰显**：Multi 功率页**长按 SET（≥450 ms）直接开关当前组（OFF/ON）**，焦距与次数/频率页**长按 SET 直退主控功率页**；功率触及最低/最高档或焦距触及 `Auto`/`200mm` 时对应 `-`/`+` 自动变灰防误判。
  - **V100 次数/频率页顶栏组标、极值灰显与全系选灯试闪防呆点**：V100 顶栏 `Multi` 右侧新增橙色当前组标、底栏 `-`/`+` 同步支持极值灰显；iT32/iT32R 与 V100 在联调勾选部分组时均亮起橙色防呆提示点，防止漏退联调影响正常拍摄。

七款固件均通过 `verify_master.py`、全部 10 套回归测试（147 项）及手势/动画/按压高亮专项仿真验证；实机手感、动画流畅度、出光与无线通信仍需真机确认。

## 历史更新 · iT32 / iT32R & V100 五卡口 Multi R10

**V100 五卡口（S/C/F/N/O）界面全面精修**：次数/频率页标签移至数字右侧并居中留白；Multi 主控页左下角统一为原生两行式 `焦距 / AUTO`；顶栏 `联调`、返回键与联调选组/数值页全面升级圆角卡片与圆点选中标记，替换锯齿位图为矢量返回/撤销图标，统一中文字号；优化从属与主控 `1/1024 +0.x` 左右间距。五卡口均通过全部 10 套回归测试及 114 帧无底图泄露验证，实机观感与触控仍需真机确认。

### iT32 / iT32R Multi R10

iT32 和 iT32R X5 的 Gr 与 Multi 焦距页面统一改为**纯线性相对滑动**（共享 `zoom_rel()` 逻辑）：每 `15 px` 步进 1 档，全程 9 档（`Auto` 到 `200mm`）约 `135 px` 半程即可滑完，消除原有绝对坐标映射导致的左右死区、慢拖不动和快滑跳底问题；抬手及触达端点自动清零余量，反向拖动即刻回退，同时保留原有 `+`/`-` 点击微调与全部 R9 修复。Unicorn 仿真下两款固件均通过全部 10 套回归测试及 Gr/Multi 焦距专项边界测试；实机手感仍需真机验证。

## 历史更新 · iT32 / iT32R Multi R9

iT32 和 iT32R X5 的主控选组隐藏（隐藏不需要的组别）新增关机记忆，Gr 与 Multi 模式互通，断电重启及 Sector 2 滚动擦除后保留设置，恢复出厂设置自动清零。

修复 Gr 分组模式下 M/A/B 组从 TTL 切换回 M 档并拖动功率条时，小数部分残留绿色的问题，统一为纯白显示。

修复在主控页面反复拖动功率条与上下滑动时因 LVGL 样式过渡动画（`_lv_obj_style_create_transition`）频繁 `realloc` 造成堆碎片并触发内存不足闪退的问题。Unicorn 仿真下两款固件均通过全套 147 项回归、9 项持久化验证及 20 轮高强度拖动/滑动 + 5 轮 Gr↔Multi 切换压测（0 崩溃）；实机断电记忆、出光与无线通信仍需真机实测。

## 历史更新 · Multi 联调 R8

iT32 和 iT32R X5 的 Multi 机顶与从属页支持单击功率关闭，再点 OFF 恢复。主控 SET 依次选择组别、功率（含 OFF）、次数、频率。选中 OFF 时显示橙色下划线，拨轮第一格恢复功率。修复快选后组别滚轮和功率条失去响应的问题。主控功率页、机顶、从属和下拉菜单统一显示 Step，补全次数和频率标题，统一预设页中文字号。

Gr 和 Multi 中已开启的 M、A 等组号显示白字，保留彩色下划线。Multi 联调沿用 Gr 的选灯规则，橙色表示已选。点 ALL 全选或取消全选，点右下角返回箭头退出。

**选灯试闪**　勾选后仅选中的灯参与试闪，未勾选时所有已开启组参与。未选组会临时关闭，拍摄全部组前请退出联调并确认恢复。本机 M 与无线 A 独立，M 可调功率、次数和频率，焦距仅对无线组生效。

V100 Multi 主控可直接点组标或 OFF 开组。焦距页复用 Gr 的原生选中行，保留滚动位置、白框和橙色滑条。减少快速滚动和 Hz 调节时的重复绘制。V100C 从 A 组开始，其余四个卡口支持本机 M。

七份固件从源码独立重建后 SHA-256 一致。V100 共用交互在 N 口验证，五卡口共检查 570 帧。模拟回放无法确认实体屏幕闪烁、实际出光、无线通信和机身握手表现。 [下载测试日志](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Checks.zip)

### iT32 与 iT32R · Multi R8 + TTL 1210

无线从属使用 TTL 和「自动跟随」时，修复 X3-F、X3 Pro-F、X3-O 和 X3 Pro-O 发送完整 Direct EV 数据但没有 B9 时可能沿用上次功率的问题。增加连续帧、残帧及组别检查。保留原生 B9 优先级、机顶算法和内嵌 X5 固件。

尼康沿用 R6 逻辑。模拟丢失 B9 时，E5 反算样本与原功率码相差 1。完整收包的普通同步和高速同步回放均通过。尚未实机验证曝光精度、后帘时刻和无线可靠性。

iT32 与 iT32R X5 的从属 Multi 加减键和滑条跟随 Gr 步长与最低功率设置，最低可调至 1/1024。索尼机顶 M 档回报保护保持不变。

![从属 Multi](screens/iT32R/Multi-RX.png)

主控 Multi 单击中央功率数字或 OFF 切换当前组开关。横滑从当前值开始，慢滑微调，快滑加速。OFF 和功率分母居中，频率和焦距字高各增加 6 像素。主控画面在下拉菜单下方绘制，修正菜单遮挡和进入时短暂显示原厂频闪页的问题。

下拉菜单的群拍、预设、联调和步长使用 30 像素字模。可用的联调和预设保持深底白字，选中时仅加白框。Multi 下群拍仍不可用。机顶和从属 TTL、M、Multi 顶栏显示 Step。

联调选组页用拨轮选择已开启的组、ALL、参数栏或返回箭头。调值页短按 SET 进入白框导航，转动拨轮选择控件，再按 SET 确认。选中中央读数后按 SET 可切换参数。点右上角三角回选组页，再点返回箭头退出。

| iT32 · 主控功率 | iT32R · 关闭当前组 |
| --- | --- |
| ![主控](screens/iT32/Multi-Master.png) | ![OFF](screens/iT32R/Multi-OFF.png) |
| ![下拉过程](screens/iT32/Multi-Slide.png) | ![联调导航](screens/iT32R/Link-Value.png) |

本次不改 TTL 或待机逻辑。iT32R 偶发不休眠仍待实机确认。

<details>
<summary>查看菜单与待机模拟结果</summary>

两款固件通过 14 组菜单导航、10 组 SET 操作和 204 个画面检查点。另已回放主控首帧、下拉与回弹、单击开关、快慢滑动、联调、焦距、无线发包和预设恢复。独立重建与 BIN 校验一致。未在实体灯或机身上验证，实际出光与无线通信仍需实测。

此前的 iT32R X5 待机回放记录如下。机顶和主控的本地模拟均到达 STOP 入口。六卡口机顶收到完整的半按测光帧后均恢复显示，索尼另测仅熄屏、主控及恢复后首帧即测光。索尼 Multi 机顶与主控另用修改模式位并重算校验的模拟帧，验证熄屏后测光、空闲后重入 STOP、首帧测光及空闲帧后测光。输入 M 档测光帧会切回 M，实机首帧尚未采集。USB 连接、机顶 M 档开启 S1/S2 光控会阻止深睡。屏幕关闭和整机待机分别计时。未测实机电流、首帧电气时序或实际放电，偶发不休眠原因仍待确认。

</details>

### V100 · Multi UI R8

![主控 Multi](screens/V100-Multi-R8/V100-Master.png)

V100 主控 Multi 使用 Gr 的组别列表和滑动惯性，右栏加粗显示次数与频率。Gr 与 Multi 顶栏均可切换 1/3 和 1/10 步长、进入联调。S、F、N、O 可单独调节本机 M，C 从 A 组开始。Multi 联调支持本机 M（如有）及 16 个无线组。

Gr 主控手动功率、Multi 主控、机顶和从属 Multi 支持同一次滑动先微调再加速，反向时清除补偿。修正切换步长后滑不到端点的问题，以及 S、C、F、O 在 Gr 三分之一档小数调节时可能卡死的问题。

已通过七款固件校验、V100 五卡口主控回放及 20 组机顶和从属模拟。尚未实机验证屏幕刷新、触控手感、相机通信、无线联动和实际出光。

## 主控频闪与联调

主控可给 A–F、0–9 共 16 个远端组分别设置功率、次数、频率和焦距，也可以选中多组一起调。常规手动功率最低可选 1/1024。iT32 系列把常用中文菜单字放大加粗，用高亮区分群拍开关，并增加频闪拨轮加速和索尼机顶低功率保护。V100 五卡口采用三行频闪列表。

## 从两组开始联调

iT32 和 iT32R 在主控频闪页下拉点「联调」。V100 从顶栏或聚合菜单进入。三款灯都按各自的 Gr 界面分开选组和调值，单独调一组时只勾选那一组。

| iT32 系列 · 下拉选联调 | Multi · 步长 |
| --- | --- |
| ![联调白框](screens/iT32/Drawer-Multi-Link.png) | ![步长白框](screens/iT32R/Drawer-Multi-Step.png) |

| V100 · 调整次数与频率 | 调值页 · 全部已开启组 |
| --- | --- |
| ![V100 · 调整次数与频率](screens/V100-Multi-R8/V100-Frequency.png) | ![调值页 · 全部已开启组](screens/V100-Multi-R8/V100-Link.png) |

例如 A 为 1/1024，B 为 1/512。勾选 A、B，在「选组」下把功率加三分之一档，点「应用」。两组分别变为 **1/1024 +0.3** 和 **1/512 +0.3**。这时回到选组页取消 B，再调整就只改变 A。

在顶部选择 ALL 或「选组」。全调与「选组」分开记录。调节时实时发送，数字表示当前范围的相对变化。点「应用」确认当前范围内四个项目的改动，偏移归零。两个范围的改动都要保留时，分别应用一次。「复位」或退出联调会撤销两个范围未应用的改动，保留已经确认的参数。点顶栏带箭头的「选组」回选组页。点 ALL 全选或取消全选，右下角箭头退出联调。

- **iT32 和 iT32R** 可将频闪参数保存到预设。Gr 菜单中的「群拍」黄字为开、白字为关、灰字为不可用。频闪下群拍不可用。
- **V100** 现已支持将频闪参数（功率、次数、频率、开关、变焦）与 Gr 预设混存至 8 个原生槽位并掉电保留，频闪下无线造型灯可实时遥控，群拍保持置灰。
- **焦距**　主控可发送 200 mm。实际焦距取决于从灯的无线变焦支持范围和锁定设置。此前回放的 iT32、iT32R 和 V100 接收固件将 24 mm 映射为 28 mm，将 135、200 mm 映射为 105 mm。其他机型需单独确认。

## 升级与回退

先记录重要设置和预设，备好原固件。文件名和设备版本号沿用原厂编号，下载后请按型号和校验值区分。用 Godox G3 V1.1 或更高版本刷写，普通 iT32 可在关机时按住 SET 再连接 USB。旧版可能无法读取新频闪预设，建议先用空槽测试。

[神牛固件](https://godox.com/firmware-flash/) · [Godox G3](https://www.godox.com/firmware-launcher-installers/)

[七款固件 SHA-256](SHA256SUMS.txt)
