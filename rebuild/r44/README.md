# 从原厂固件重建 iT32 和 iT32R 通用版 R44

请从仓库根目录执行。两款灯一起构建，圆头版会复用同一次构建生成的普通版组选环与 X5 联动代码。无需预先下载改版固件、切换旧提交或应用历史差分。已有 R42 的用户可以直接使用 [R44 增量源码](../../iT32/source/r44/)。

## 原厂输入

请将自备的两个原厂文件放在同一个目录。脚本会先核对 SHA-256。

| 文件 | SHA-256 |
| --- | --- |
| `iT32_V1.18.bin` | `34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2` |
| `iT32R_V1.02.bin` | `42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13` |

## 构建

验证环境为 Apple Silicon、Python 3.11、Zig 0.16.0 和 LLVM 23.1.7。请将支持 ARM 的 `clang` 和 `ld.lld` 加入 PATH。Keystone 需要本机支持的 0.9.2 动态库。macOS ARM64 若只装到了 Python 绑定，请安装匹配的 libkeystone.dylib 并确认 Python 可以导入 keystone。

```sh
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install -r rebuild/r44/requirements.txt
export IT32_ZIG="$(python -c 'from pathlib import Path; import ziglang; print(Path(ziglang.__file__).parent/"zig")')"
sh rebuild/r44/run.sh /原厂输入目录 /仓库外的全新输出目录
```

保持 Python 默认断言开启。输出目录必须尚不存在。最终文件在输出目录的 `R44/` 下。请对照[发行摘要](发行逐字节核对.tsv)核对机型和文件，两个机型不可互刷。其余目录用来核查中间阶段。

## 源码与验证范围

- [早期组件](early/iT32/source/rebuild/说明.md)包含 X3Pro 手动功率同步、双列 TTL、主从切换与 X5 底座的复原代码。部分以汇编形式恢复，历史组件还包含固定指令和资源。此仓库没有神牛原厂工程。
- [准备脚本](prepare.py)将仓库现有源码复制到独立输出目录。中期只重建两款灯及圆头原始底座对照。V100 仅使用共用配置，不需 V100 固件。旧母版使用历史 radioR.S，随后切回 R40 版本。
- [R41、R42 的构建脚本](late.py)根据链接后的符号生成跳转，再调用公开的 R44 增量构建流程。各阶段均有摘要检查。
- 复现验证只确认发布文件内容一致，未新增实机测试。旧版故障回放和历史截图不在本次构建范围内。请遵守[仓库使用限制](../../README.md)。
