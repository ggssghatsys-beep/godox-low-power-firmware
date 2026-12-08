# iT32 V1.18 离机选灯与联调转场测试版

适用 iT32 和带独立 M 组的 X5 卡口。选灯页针对原厂离机灯，要求主控上的本机 M 组已设为 OFF。佳能 X5 C/Cm 的分组布局不开放选灯页。联调转场沿用独立动画测试版。

1. 在主控页长按本机 M 组切到 OFF，再从屏幕左边缘向右滑进入选灯页。
2. 选择离机组，等同步提示消失后按试闪键。涉及相机快门、TTL 或高速同步的行为请以对应卡口的实测为准。
3. 用返回键、实体 MENU 或从右边缘向左滑回主控。退出时恢复临时停用组的原手动功率或 TTL 补偿。
4. 在选灯页关机后，用同一频道、无线 ID 和分组布局重新启动。等无线主控就绪，固件会补发恢复。离机灯没有回执，主控无法确认每盏灯都收到。恢复日志满时暂停新的临时关组。

已核对构建、补丁入口和容器校验。断电补发和各卡口实际表现待实机。更新文件中的 X5 数据与联调动画基线相同。

BIN SHA-256 为 `b44e36b3ef95b27ba8e577e64d2259015d4e511ae8150722dd3fb46fa954f4d7`。

## 重建

将 `Godox-iT32-V1.18-Presets-Continuous-Group-Ring-Test.zip` 放到此目录。使用 Python 3 和 Zig，并把下面的 Zig 路径改成实际路径。用 `--selective-radio` 启用选灯功能。

    python build_zoom_step.py Godox-iT32-V1.18-Presets-Continuous-Group-Ring-Test.zip rebuilt.bin --zig C:/path/to/zig.exe --selective-radio
