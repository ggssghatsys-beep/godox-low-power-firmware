# V100 无线 TTL 与机顶功率换算

本次更新使用协议仓库提交 [`d03dd6c`](https://github.com/shengmojiaogexing/godox-firmware-lab/commit/d03dd6c877479cc9797c15cca0050b88e33f01b0)。五个 V100 的输入取自本仓库 [`9b9276e`](https://github.com/ggssghatsys-beep/godox-low-power-firmware/tree/9b9276e2d12592912d21518b293b1eed06875e2d/V100)。`upstream/` 随附原始算术实现和许可证。

- 佳能修正机顶与主控的闪光曝光补偿（FEC）溢出和机身固定偏移。尼康修正高 ISO 与正负补偿在普通及高速同步下的换算。两者分别使用原补丁区尾部的 60 与 136 字节。
- 富士修正暗部的功率跳变与亮部截断。OM 修正负补偿和亮部回绕。索尼修正负补偿下溢，并沿用机顶单灯手动模式的 M256-test1。
- 富士和 OM 主控在 Linear 模式下，按照热靴 B6 的普通或 HSS 状态发送广播 E0/E1，随后发送原厂 B3、组功率 B9 及定向 E5。E1 普通为 `3D`，HSS 为 `25`。非分组 B1 在同步状态 `08` 下发 `48`（富士）或 `58`（OM），表示该路径跳过灯上组补偿，功率沿用原厂广播 B9。不同的富士 FP 状态、OM 相机输入标志可能在热靴副芯片生成相同的 B1，主控只能根据实际收到的字段发包。

## 收发验证

五个最终 BIN 分别担任发端和收端，覆盖 25 种有方向的配对及普通/HSS。测试从热靴解析入口发送，读取 SPI 发包字节，将属性按顺序送入另一份固件的 RF FIFO，并核对组功率和旧格式回退。四个输入功率、各组及 OEM/Linear/Auto 组合共检查 1,320 次接收结果。五口均与仓库 iT32 V1.18 在 A 组完成双向普通/HSS 对测。两款灯分别使用自身的热靴换算结果。

X3、X3 Pro 的富士和 OM 属性流取自固定上游版本的发送代码。五个接收端共通过 330 次定向能量检查。A–E 组的地址隔离单独测试。HSS 布防使用原厂 B3。收到后帘 E0/E1 后，测试中的原厂布防状态与前帘相同。预闪广播掩码能保存，实机射频、后帘出光时刻、预闪测光及 HSS 照度仍待验证。索尼半按快门路径通过 101 个 M 档功率码、三种同步设置的回归，机身是否卡死仍待实机复测。

## 复建与复跑

从仓库根目录执行以下命令。复建只需 Python 3 标准库，指令仿真还需要 Unicorn 2.x。可以对最终下载的 `V100/` 直接运行三个 `verify_*.py`。

```sh
tmp=$(mktemp -d)
git archive 9b9276e2d12592912d21518b293b1eed06875e2d V100 | tar -x -C "$tmp"
src=V100/source/ttl
python3 "$src/build_release.py" --input-dir "$tmp/V100" --output-dir "$tmp/built"
for bin in "$tmp/built"/*.bin; do cmp "$bin" "V100/$(basename "$bin")" || exit 1; done
python3 "$src/verify_local.py" --input-dir V100
python3 "$src/verify_wire.py" V100 --vectors "$src/vectors.json"
python3 "$src/verify_peer.py" V100 iT32/iT32_V1.18.bin
```

`build_release.py` 校验父镜像，生成算术补丁，再应用 `release.json` 记录的 F/O 发送端改动。最后在原菜单的两个中文发射选项中写入「神牛TTL」和「精准线性TTL」，使用图片补丁区的空闲空间补齐五个字形，再还原下拉菜单的原厂造型灯回调并检查最终 SHA-256。可用支持 ARM 的 Clang 和 LLD 单独从 `tx.S` 复汇编，校验改动与发布记录逐字节相同。

```sh
python3 "$src/assemble_fo.py" --input-dir "$tmp/V100"
```

[五卡口配对与 iT32 双向结果](verification/duplex.jsonl) · [X3/X3 Pro 接收与回退](verification/x3-rx.json) · [富士与 OM 发包对照](verification/fo-tx.json) · [索尼半按快门路径](verification/sony.txt)
