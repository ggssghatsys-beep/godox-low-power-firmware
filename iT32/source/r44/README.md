# iT32 / iT32R 通用版 R44 增量源码

如需从原厂开始，请使用[完整重建流程](../../../rebuild/r44/)。

本目录包含从公开 R42 到 [R44 发行版](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/multi-link-r44-20261228) 的两项改动。构建依赖 R42 的完整通用镜像，不包含原厂工程。七个底座分片均沿用 R42。

- model.S、model.ld 处理佳能主控下机顶造型灯的单独显示和控制，保留 ALL 原有组目标。
- sleep.S、sleep.ld 在待机探测期间抑制造型灯输出，保留睡前的开关和档位。正常唤醒后由原调光任务恢复。保护关断仍优先。
- build.py 复用仓库 sony-zh/elf.py，核对两款输入的 SHA-256，编译并链接补丁，写入跳转，更新固件校验，核对两款输出的发行摘要。

## 复现

使用完整 Git 仓库，在根目录运行。需要 Python 3.9+、支持 ARM 的 clang 和 ld.lld。浅克隆需先获取 R42 标签。请使用空的输入目录和不存在的输出目录。

```sh
mkdir r42-input
git show multi-link-r42-20261227:iT32/iT32_V1.18.bin > r42-input/iT32_V1.18.bin
git show multi-link-r42-20261227:iT32R/iT32R_V1.02.bin > r42-input/iT32R_V1.02.bin
python3 -B iT32/source/r44/build.py r42-input r44-output
```

两款输出已与发行文件逐字节比对。该验证只覆盖构建一致性，不能保证极短半按在通信失答时必然唤醒。请遵守仓库根目录的使用限制。
