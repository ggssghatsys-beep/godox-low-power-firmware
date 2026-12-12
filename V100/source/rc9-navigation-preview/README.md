# V100 RC9 主控导航修复版源码

本目录包含五个卡口的补丁源码、构建基线和布局清单。完整源码包还包含前序 UI 共用与压缩补丁、回放环境、原始测试数据和 LCD 图像。[完整源码和测试包](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/v100-five-mount-rc9-navigation-preview/V100-RC9-navigation-source-tests.zip) · [固件与版本说明](../../experimental/rc9-navigation-preview/)

## 重建

在本目录执行以下命令。发布包使用 Python 3.9、Clang 21 和 Zig 0.16.0 构建。可用 `--clang` 和 `--zig` 指定工具路径。

```sh
python3 source/build.py --base-dir base --out-dir rebuilt
```

`base/` 中是编译输入，`rebuilt/` 中是本版产物。构建器按卡口核对输入和输出 SHA-256。构建、回放和验证范围见[发布测试说明](../../experimental/rc9-navigation-preview/validation.md)。
