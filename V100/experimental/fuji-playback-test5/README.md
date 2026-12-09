# V100F V1.03 回放跳档对照测试 5

仅供富士卡口 V100F 对照测试。机顶单灯 M 档低于 1/256 时，由灯体决定功率。退出回放或正常拍摄期间，富士 B0 功率回写均保留灯体设定。要恢复机身调功率，先在灯体上调到 1/256 或更亮。

相对测试 4 只修改一个比较阈值字节。仿真已覆盖 0.1 EV、0.3 EV 两种步长，功率码 81–100，无暂停标志和超时的回写、D1 回报与闪光定时。实机请在灯体设 0.3 EV、1/512，进照片回放，再不碰快门返回拍摄，观察刚返回与两秒后的灯体读数。

从提交 `f6cfc7e` 的 `V100/V100F_V1.03.bin` 重建和验证，验证环境沿用 `V100/source` 的依赖。

```sh
python build_test5.py /path/to/test4.bin /tmp/test5.bin
PYTHONPATH=../../source python verify_test5.py /path/to/test4.bin /tmp/test5.bin
```

测试 5 SHA-256 `bc91ae6e60ec9851c8aa68d0f0d0fdf8a2cdc0dd5cdc4a4c611da71b51249795`
