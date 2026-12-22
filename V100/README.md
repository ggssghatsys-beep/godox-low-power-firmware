# V100 五卡口 · Multi UI R40

## **禁止一切商业性行为，包括但不限于收费分发、收费安装或代刷、捆绑销售、付费下载，以及利用本项目固件、源码或其修改版本提供任何收费服务或牟利。**

> **Multi UI R40 更新**　五卡口的 BIN 和[校验表](SHA256SUMS.txt)已同步。群拍恢复 Multi 预设时，即使只有开关状态变化，也会同步对应无线组。按 SET 切换功率和参数页时，正在拖动的手指需抬起后才能继续调节。联调右缘可点选或左滑退出，滑出点按范围再折返不会误选参数。恢复预设时，未保存或无效的焦距保留当前值。Multi 主控列表底部的黑色分隔带不再触发行点击。LTDC 刷新超时计数迁至独立 CCM 保留槽位，主控与联调页共用 `ltdc_complete()`，锁屏分支仅拦截触屏输入。R40 新增 V100S 索尼热靴 1/10 档回传钳位、移除冗余 `blend565` 并完成 `panel.c` 模块化拆分与 `read_input` 六阶段拆分（五卡口各净省 20~26 B Flash）。五卡口已通过全部 23 组 Unicorn 离线回归。实体屏幕刷新、Flash 掉电预设写入和实际出光仍待实机验证。

## 12 月 22 日 · 五卡口固件下载

请按灯体卡口选择对应的 Multi UI R40 固件。[返回全部机型](../README.md#最新固件下载)

| 灯体与卡口 | 直接下载 BIN | 分卡口包 |
| --- | --- | --- |
| [V100S · 索尼](../screens/V100-Multi-R8/) | [V100S_V1.06.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100S_V1.06.bin) | [含说明的 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100S-V1.06-Multi-UI-R40.zip) |
| [V100C · 佳能](../screens/V100-Multi-R8/) | [V100C_V1.11.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100C_V1.11.bin) | [含说明的 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100C-V1.11-Multi-UI-R40.zip) |
| [V100F · 富士](../screens/V100-Multi-R8/) | [V100F_V1.03.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100F_V1.03.bin) | [含说明的 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100F-V1.03-Multi-UI-R40.zip) |
| [V100N · 尼康](../screens/V100-Multi-R8/) | [V100N_V1.05.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100N_V1.05.bin) | [含说明的 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100N-V1.05-Multi-UI-R40.zip) |
| [V100O · OM SYSTEM／松下](../screens/V100-Multi-R8/) | [V100O_V1.04.bin](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100O_V1.04.bin) | [含说明的 ZIP](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100O-V1.04-Multi-UI-R40.zip) |

**V100 Multi UI R40 正式版** · [发布说明](https://github.com/ggssghatsys-beep/godox-low-power-firmware/tree/main/releases/multi-link-r40-20261222) · [五卡口合集](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/V100-Multi.zip) · [界面对照](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Preview.html) · [源码与固定输入](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Source-Rebuild.zip) · [完整中文说明书](../docs/V100-使用说明书.md) · [附件校验](https://raw.githubusercontent.com/ggssghatsys-beep/godox-low-power-firmware/main/releases/multi-link-r40-20261222/SHA256SUMS.txt)

## Multi UI R40 更新（C / F / N / O / S 五卡口同步）

- **修复 Multi 主控快速上下滚动黑区闪烁**：在 `flush()` 前后加入原子关中断重臂序列（`cpsid i` → 置 `flushing / flushing_last` → `flush()` → `cpsie i`）消除 LTDC 行中断与渲染竞态，并补齐 `sync_ring()` 防溢出与 Multi 原生 250 ms 吸附定时器拦截。
- **统一 Multi 与 Gr 卡片亮度**：Multi 主控功率条空槽与 LINK 卡片底色统一为 `0x2945`，OFF 组标对齐 `0x4208`，禁用标签提亮至 `0x94b2`，黑缝收窄至 `2 px`。
- **补齐 Multi / Gr 联调及次数频率页右缘左滑回主控**：Multi LINK 三态（`PICK / VALUE / PARAM`）、Gr LINK 及次数/频率页均支持右缘左滑直接返回主控，消除边缘滑动误触高亮。
- **消除返回主控闪 `M/A/B` 与锁屏/抽屉/Zoom/群拍一致性修复**：修复 LINK/3×3/预设/造型灯/Zoom 返回首帧显示原组别（含 V100C `SHIFT=0` Zoom 返回错组）；修复 Multi 锁屏漏出 Gr 绿色行、Gr 拉抽屉顶栏裁剪、预设标题延迟、Multi Zoom 72 px 黑边及群拍退场附带广播时序窗口。（以上均经 Unicorn 仿真与帧缓冲核对通过，物理 LTDC 扫描、实机出光与空口仍需真机确认。）

## Multi UI R36 更新（C / F / N / O / S 五卡口同步）

- **下拉菜单与焦距页交互修复**：修复 Multi 下拖拽下拉菜单过程黑屏（拉出过程实时显示）；修复焦距页下拉菜单无法触发 `Gr ↔ Multi` 切换的问题（切换时自动干净退出焦距页）。
- **Multi 联调（LINK）1:1 对齐原生 Gr 风格 + 消除退出 3×3 菜单闪现 `1/1`**：重构联调选组、调值与 2×2 参数卡片布局及深色卡片配色，完全对齐原生 Gr 联调；退出 3×3 横向菜单首帧即刻呈现 Multi 主控，0 帧 `1/1` 闪现且无菜单角残留。
- **修复 Multi 试闪仅闪 1 次**：本机 `M` 与远端无线组按下 TEST 均按设定的次数与频率完整连闪，同时消除停止本机 `M` 频闪时误向无线广播 `0x21` 终止帧影响远端组的问题。
- **从属与机顶 Multi 小数档（`+0.x`）完整显示**：覆盖 `1/1`～`1/1024`（含锁屏状态），且严格保持 `10.0` 数值模式（如 `4.7`）原生显示。
- **单人 vs 群拍（All-Shoot）Multi 无线防干扰同步**：单人模式下切入 Multi 同步全部 16 组（未开组下发 `OFF` 防误闪），单组调节先定向单播切 Multi 再发功率/OFF；群拍模式下切入/切出 Multi 与频道变更不发全组广播、不扫未动组，仅对明确编辑或开关的组定向单播切 Multi + 功率/OFF。（以上均经 Unicorn 仿真验证，实机出光连闪、触控手感与群拍空口仍需真机确认。）

## Multi UI R35 更新（C / F / N / O / S 五卡口同步）

- **修复拨盘快滚与连续滑动缺组/黑屏 + 16 位溢出防护**：将 Gr 环形列表排布提前至 LVGL 渲染前执行、移除首行快返并加入多圈滚动 `int16_t` 整圈防回绕归一化（五卡口 7,206 次刷新 0 缺行、0 缺标）。
- **TX Multi 无线造型灯真发帧与全路径零残发**：放行五卡口周期造型灯发送函数在 Multi 下的拦截分支，补齐触摸与编码器退页/切模式/转 RX 队列清理（五口均恢复 8 帧且 0 残帧）。
- **新增 Multi 预设完整持久化支持**：复用原厂 8 槽位 `VPM2` 日志扩展区实现功率、次数、频率、启用与变焦的保存、覆盖、应用、清空、删除与冷恢复，兼容旧 Gr 存档，零额外静态 RAM，同时以 44 B 只读 Flash 隔离修复预设页中英文字重混用。
- **试闪安全与交互完整性**：修复 Gr 试闪 `M = OFF` 零预闪与 Multi `M = OFF (255)` 防越界误闪；修复 Multi 锁屏触摸穿透（保留原生 SET 长按解锁）、Gr 过渡帧越界读、3×3 宫格返回列表跳飞、`LINK` 联调 CCM 复用冲突、Gr 倒数第二组变焦第三行空黑、V100N 底部右缘左滑进变焦、极左变焦点击与 156px 橙色按压框对齐。（以上均经 Unicorn 仿真验证，实机出光、空口及掉电恢复仍需真机确认。）

## Multi UI R11 界面精修

- **次数 / 频率页**：`次数` 与 `频率/Hz` 移至数字右侧并居中留白，彻底解决贴边问题。
- **主控页底栏与顶栏**：左下角统一为原生两行式 `焦距 / AUTO`；顶栏 `联调` 与底部 `返回` 升级圆角按钮并收轻字号。
- **联调选组与数值页**：全部升级圆角卡片与圆点选中标记，对齐原生 Gr 选组风格；用矢量返回/撤销图标替换锯齿点阵；统一中文字号与按钮高度。
- **低功率排版**：优化从属及主控 `1/1024 +0.x` 与左右 `-`/`+` 间距。

## Multi 联调 R8

Gr 和 Multi 中已开启的 M、A 等组号显示白字，保留彩色下划线。Multi 联调沿用 Gr 的选灯规则，橙色表示已选。点 ALL 全选或取消全选，点右下角返回箭头退出。

**选灯试闪**　勾选后仅选中的灯参与试闪，未勾选时所有已开启组参与。未选组会临时关闭，拍摄全部组前请退出联调并确认恢复。本机 M 与无线 A 独立，M 可调功率、次数和频率，焦距仅对无线组生效。

V100 Multi 主控可直接点组标或 OFF 开组。焦距页复用 Gr 的原生选中行，保留滚动位置、白框和橙色滑条。减少快速滚动和 Hz 调节时的重复绘制。V100C 从 A 组开始，其余四个卡口支持本机 M。

V100 主控 Multi 使用 Gr 的组别列表和滑动惯性，右栏加粗显示次数与频率。Gr 与 Multi 顶栏均可切换 1/3 和 1/10 步长、进入联调。S、F、N、O 可单独调节本机 M，C 从 A 组开始。Multi 联调支持本机 M（如有）及 16 个无线组。

Gr 主控手动功率、Multi 主控、机顶和从属 Multi 支持同一次滑动先微调再加速，反向时清除补偿。修正切换步长后滑不到端点的问题，以及 S、C、F、O 在 Gr 三分之一档小数调节时可能卡死的问题。

已通过七款固件校验、V100 五卡口主控回放及 20 组机顶和从属模拟。尚未实机验证屏幕刷新、触控手感、相机通信、无线联动和实际出光。

**2026 年 12 月 15 日预发布 · 保留滑动 Test1**　S、C、F、O 口在主控滑回菜单时，等页面切换完成再恢复选灯或预设，避免新旧页面同时占用绘图内存。N 口未复现同一死循环，沿用原来的返回流程。五个卡口都处理了按住屏幕切页后，松手误点新页面的问题。

保留上一版的机顶与主控切换保护、频闪分页联调和原拨轮步进。设备版本号沿用原编号，请按灯体卡口选包并核对校验值。升级前请备好原固件，记录常用设置和预设。


[发布说明](https://github.com/ggssghatsys-beep/godox-low-power-firmware/tree/main/releases/multi-link-r40-20261222) · [界面图集](../screens/) · [离线图集](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Preview.html) · [五口滑动验证](../sony-zh/diagnostics/V100-MOUNT-SWIPE.md) · [索尼详细记录](../sony-zh/diagnostics/V100S-SWIPE.md) · [源码包](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/multi-link-r8-20261216/Source-Rebuild.zip) · [重建说明](../sony-zh/master-ui/) · [固件校验](SHA256SUMS.txt)

> 此前滑动修复版的模拟中，S、F、O 在常规条件下复现卡死，C 在额外占用 1,152 字节内存后复现。修复版完成对应的加压回放。两次手势仅隔 15 毫秒时仍可能漏掉抬手，松手后再滑一次可恢复。尚未实测机身、从灯和射频。

切页期间可能忽略新的请求。若动画结束后停在菜单，可直接点开选灯或预设。唤醒与时钟事件同时到达时仍可能漏掉首次唤醒。

## 在主控频闪页调节

主控点当前组号切换 OFF，横滑功率区进行相对调节。点左下角进入 Gr 共用焦距页。机顶和从属 Multi 支持 0.1 EV 微调。

联调时，先勾选组别再点底部「功率」。顶部 ALL 调整所有开启组，「选组」仅调整勾选组。点三角返回选组，点中央数值选择功率、次数、频率或焦距。横滑读数或点加减号调节。「应用」确认当前范围，左侧复位图标撤销两个范围尚未应用的改动。

以下为 V100N 固件模拟画面。

| 主控 | 联调 |
| --- | --- |
| ![主控](../screens/V100-Multi-R8/V100-Master.png) | ![联调](../screens/V100-Multi-R8/V100-Link.png) |

| 选组 | 参数 |
| --- | --- |
| ![选组](../screens/V100-Multi-R8/V100-Pick.png) | ![次数和频率](../screens/V100-Multi-R8/V100-Frequency.png) |

- **次数上限**　频率或功率变化时，次数可能按原厂限制自动下调。低于 1/128 的功率沿用 1/128 行限制。
- **保留范围**　频闪参数支持跨菜单、Gr 往返保留，并可保存至 8 个原生预设槽位掉电持久化（与 Gr 预设混存隔离；含 Multi 扩展的新日志降级旧版时可能回退至更早快照，降级前请记录参数）。频闪下「群拍」置灰。

## Gr 主控操作

主界面短按开机键打开聚合菜单，普通子页短按回当前模式主页。主控也可从左缘右滑打开聚合菜单。从焦距、联调、造型灯、设置等子页短按实体开机键返回主控。点主控左下角变焦按钮直接进入分组焦距控制，也可以从主控右边缘左滑进入、再右滑返回。五个卡口的 AUTO 已统一为居中的大号粗体。


## 无线 TTL

主控与从灯设为相同频道和无线 ID，从灯选择主控已启用的 TTL 组。使用扩展无线 TTL 时，主控选「精准线性协议」（TTL TX Linear），从灯选「TTL 接收 Auto」。主控默认使用「Godox协议」（Godox）发送原厂格式。S 口保留 M256-test1 半按快门改动。

## Multi 末尾组别与焦距

![9 组焦距](../screens/V100-Multi-R8/V100-Zoom.png)
