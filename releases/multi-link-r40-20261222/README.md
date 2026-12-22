## 全系 7 固件 · Multi R40（2026-12-22）

### 主要更新
- **索尼 MI 热靴 1/10 档功率回传钳位**：补齐 iT32 / iT32R（X5S）与 V100S 子 MCU 的 M 与 Multi 模式索尼 MI 回传边界钳位，新增 `test_sony_mi_clamp.py`（1,908 项断言全通过）。
- **未定义行为修复与第四轮 Flash 优化**：修复 `rslots.h` 预设保存未初始化栈字节 UB；优化 `quick_touch`、`blend565`、`cn()`、32-bit `Pulse` 比较与字模布局，零新增静态 RAM。
- **第五轮模块化架构重构与单大函数拆分**：
  - 统一 `sony-zh/flash_math.h` 无线协议常量与 `zpack_*` 编解码；
  - `build_master.py` 拆分为 `build_master.py` / `toolchain.py` / `it_map.py` / `it_build.py` / `v100_build.py`（全部纳入 `provenance.py` 摘要追踪）；
  - `panel.c` 拆分为 6 个职责头文件（`v100_{state,rf,nav,input,render,presets}.h`），`read_input` 拆分为 6 个 `always_inline` 阶段函数，V100 五卡口各净省 20~26 B Flash；
  - `live.c` 拆分为 5 个职责头文件（`it_{abi,drawer,gr,link,z63}.h`），`iT32` `liveTouch` 从 3,028 B 降至 1,880 B（-38%）并净增空闲 Flash 与最大尾段。

### 验证范围
- `verify_master.py`：七固件摘要、X5、Sony/待机与 V100 保护区间全部通过。
- 全部 **23 组 Unicorn 与静态回归测试**（含 `test_phase6c.py` `-O` 断言防呆）全部通过。
- 实体屏幕快滚与刷新时序、连闪、无线传输、Flash 掉电预设写入和触控仍待真机验证。

### SHA-256 校验
```
6c93fca2dcccdf41ba5b72a5316d47e380a1dbf7d0ff4ed1c16a6fffb00c35df  iT32/iT32_V1.18.bin
b28a9e5521e21b5090ff2cf8e08d8cba3b16e1ed775555fd4434980a010ea960  iT32R/iT32R_V1.02.bin
cd812a303d870e8455edc1724b478a67c844e259551011cc2e9844e2665021ee  V100/V100S_V1.06.bin
e728bc3685fd3c2d1146f90ceee2a7dc81ba8d0bd801e43d3facf8aa17077bb1  V100/V100C_V1.11.bin
6a5dd9f470b3850ff4abbb6e6ca06376b220bde30824b15331eac69419bdea8a  V100/V100F_V1.03.bin
8281e9f2957bd5737315dcce299bacd494acdd89060a9f819420bace8a68cb95  V100/V100N_V1.05.bin
a0b8297df10cc2f059126fa36594c0418b87f5ff3f0f11fd7b2f2e21c7be2cef  V100/V100O_V1.04.bin
```
