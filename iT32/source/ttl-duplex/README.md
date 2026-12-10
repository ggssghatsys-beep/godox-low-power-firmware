# iT32 V1.18 双列 TTL 协议版

`page.c` 实现设置页，`rx.S` 和 `tx.c` 实现收发，`storage.patch` 保存两列设置。`drawer/` 包含最终的快捷菜单补丁，`power/` 收录关机与唤醒源码。开发脚本沿用本地多阶段工作区结构。

## 从上一公开版本还原本次发布 BIN

在临时目录运行以下命令。补丁由两个公开版本的 BIN 生成，最后一步校验结果与发布附件一致。

```sh
git clone --branch it32-v1.18-ttl-duplex https://github.com/ggssghatsys-beep/godox-low-power-firmware.git firmware
cd firmware
git show 75ceac8dc90c617cad97ed35d868c96b7bfbcc79:iT32/iT32_V1.18.bin > iT32/iT32_V1.18.bin
git apply --binary iT32/source/ttl-duplex/from-preset-page.patch
(cd iT32 && shasum -a 256 -c SHA256SUMS.txt)
```

[参考项目协议源码](https://github.com/shengmojiaogexing/godox-firmware-lab/tree/19588c54d41fa11cee530154324e9deaaafda5ff/keypatch)
