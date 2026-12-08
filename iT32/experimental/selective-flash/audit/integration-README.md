# it32-selective-merged-dev（首个离机选灯实机测试包）

Godox iT32 (V1.18) 隔离合包工作区：在 `Godox-iT32-V1.18-Link-Repeat-No-Flicker-Test`（BIN SHA-256 `8936e9dc...`）无闪烁动画基础上，合并离机选灯与退出/断电恢复功能。

## 适用范围与限制
- **仅支持离机组（A–9）**：本测试包为**首个实机测试包**，仅支持离机无线组选择静音与恢复。
- **X5C / Cm（佳能布局，`C9=0`）不开放**：佳能热靴无独立本机 `M` 槽位，主控左缘滑动保持原厂触控，不进入选灯页。
- **非佳能（X5N / S / F / O / L，`C9=1`）受限入口**：必须先由用户在原厂主控长按关闭本机 `M`（`0x20000afa == 2`）才允许进入选灯页；若本机 `M` 开启或切换为佳能布局，主控保持原厂触控（若已在选灯页则立即退出并触发恢复）。
- **物理 TEST 保护**：`0x08018260` 接入 `test_local_gate_hook`，在选灯页 active master 时走原生无灯 cleanup（`0x080182c1`），不触碰闪光计时或 GPIO。

## 实机测试步骤建议
1. **前提准备**：使用非佳能热靴（X5N/S/F/O/L），在主控界面长按关闭本机 `M`（确认 `M` 为 OFF）。
2. **进入与退出**：从主控屏幕**左缘向右滑**进入选灯页；通过**右缘向左滑**、点击返回键或按**实体 MENU 键**退出（实体 MENU 直接触发 `change_page(POWER)` 并启动恢复）。
3. **小功率试闪**：先在低功率下测试选中组与未选组（`M` / `TTL` 两组各测一次），确认未选组不闪、busy 指示（黄色圆点）在发送完成后自动刷新清除。
4. **退出与断电恢复**：测试正常退出恢复一次，以及在选灯状态**直接关机/断电**后重新开机在同 `CH/ID` 下的恢复一次。

## 待实机验证项与保护边界
- 不同卡口热靴实机兼容性（含本机 `M` 自动控制方案待后续跟进）。
- 断电/直接关机恢复及群拍（All Shoot B1/BC 过滤）实机表现。
- 目标 MCU 批次 `1->0` 部分字编程及原厂从属灯无 ACK 场景。
- **Journal 满保护**：`sr_journal_write_snapshot()` 在 `cursor >= JOURNAL_CAP` 时返回 `2` 拒绝新静音快照，不擦除主设置；`storage_commit()`、`sr_rollover_guard_hook`、`sr_boot_repair_guard_hook` 在有未完成恢复记录时保护扇区 2。

## 重建命令
```powershell
python build_zoom_step.py ../../outputs/Godox-iT32-V1.18-Presets-Continuous-Group-Ring-Test.zip combined-final.bin --zig ../ip-audit-20261206/tools/ziglang/zig.exe --selective-radio
```
