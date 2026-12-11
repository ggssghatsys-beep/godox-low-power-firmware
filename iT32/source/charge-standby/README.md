# iT32 V1.18 USB 充电与 S1/S2 待机修正

USB 充电期间暂缓整机深睡及自动关机，独立屏幕待机照常运行。灯已深睡时，插线可在黑屏状态下恢复原生充电服务。拔线后按菜单当前的「自动关机」档位重新计时。

无线关闭、M 档启用 S1 或 S2 时暂缓整机深睡，保持光控接收。此时屏幕待机和菜单自动关机照常工作。快门半按、有效快门同步、触屏和实体按键沿用前版的唤屏规则。

## 重建

从仓库根目录运行。需要 Python 3、Git 和 Zig 0.16.0。Zig 已在 PATH 中时可直接调用，也可以用环境变量 `IT32_ZIG` 指定可执行文件。浅克隆若缺少依赖标签，可以执行 `git fetch origin tag it32-v1.18-standby-wake`。

```sh
work=$(mktemp -d)
git show it32-v1.18-standby-wake:iT32/iT32_V1.18.bin > "$work/standby-wake.bin"
python3 -B iT32/source/charge-standby/build.py \
  --base "$work/standby-wake.bin" --output "$work/iT32_V1.18.bin"
cmp "$work/iT32_V1.18.bin" iT32/iT32_V1.18.bin
(cd "$work" && shasum -a 256 -c SHA256SUMS.txt)
```

| 镜像 | SHA-256 |
| --- | --- |
| 待机与热靴唤醒版基线 | `a7566637dd955df54f02f0587d1a8a9fa66fdf24a0e6b583f06b6ddcfe0ddad6` |
| USB 充电与 S1/S2 待机修正版 | `981d85a4af39dcb90b91acc4e663b84720a33191a8d8cb0e6c691d4b49286cbe` |

## 验证

固件回放覆盖机顶、主控和从属模式的各自动关机档位、USB 插拔、深睡中接入充电、S1/S2 熄屏后保持中断，以及既有快门、触屏、按键与 RTC 回归。实际充电电流和 S1/S2 实闪待样机验证。 [回放记录](verification.log)

原始回放夹具在开发工作区。具备夹具时，可将 `IT32_FIXTURE_ROOT` 指向包含 `it32-standby-fix/` 的开发目录，按上述步骤生成固件到本目录的 `candidate/iT32_V1.18.bin`，再运行 `python3 -Bu iT32/source/charge-standby/verify.py`。
