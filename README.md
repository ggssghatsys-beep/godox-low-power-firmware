# 神牛闪光灯低功率固件补丁

将下列型号的**常规手动闪光**档位延伸到 1/1024。1/256 和 1/512 都可选。iT32 和 V100N 的黄色功率条随档位移动，1/1 最长，1/1024 最短。进度条按曝光档位等距显示，实际光量需要实测。

| 型号 | 官网基础版本 | 改动 |
| --- | --- | --- |
| iT32 | V1.18 | 灯体与无线手动功率。X5 C、Cm、N、S、F、O、L 共用该灯体文件。C／Cm 使用原厂 D。N／S／F／O／L 的 Gr 页面在 C 后增加 D，包含 OFF、TTL、M、拨轮和触屏控件。 |
| V100N | V1.05 | 尼康版灯体手动功率、主控分组和无线接收五组。延伸机顶、主控和接收页面的功率条。 |
| AD200Pro II | V1.05 | 常规手动灯体和无线接收档位。扩大灯头配置中的常规手动限幅和时序查表。 |

神牛官网下载页提供原厂 ZIP 和 G3。这个仓库提供补丁源代码和验证方法，可从对应原包复现同一个更新文件。V100 的其他卡口使用各自的原厂文件，仓库当前的 V100 改动适用于 V100N。 [iT32](https://godox.com/product-e/iT32-X5.html) · [V100](https://godox.com/product-b/Flash/V100.html) · [AD200 Pro II](https://godox.com/product-b/Flash/AD200ProII.html) · [G3](https://cn.godox.com/firmware-G3/)

## 生成更新文件

Windows PowerShell 示例。输入可用官网 ZIP 或从中解压的 BIN。程序按 SHA-256 识别原始镜像。

```powershell
python -m pip install -r requirements.txt
python patch.py it32 --input .\Godox_iT32_V1.18.zip --output .\out\it32
python patch.py v100n --input .\Godox_Firmware_V100N_V1.05.zip --output .\out\v100n
python patch.py ad200proii --input .\Godox_AD200ProII_V1.05.zip --output .\out\ad200proii
```

每个输出目录有原厂命名的 BIN 和 `patch-report.json`。报告包含输入、输出哈希和每处字节修改。R3 产物应对应以下 SHA-256。

| 文件 | SHA-256 |
| --- | --- |
| `iT32_V1.18.bin` | `dc02c6709f61fc6f3d8dbe20f7fb46c585d53877931ae4d6dc6c0205cd6bcbdf` |
| `V100N_V1.05.bin` | `7889d15cad951615614614f61e3eb74d0f305d6b2a58959e9ee972617e285529` |
| `AD200ProII_V1.05.bin` | `804059f9b2c13ab68420bd52174744866699885ee3ee7aad7b220aa85d9319bb` |

## 刷写和使用

1. 保留原厂 ZIP。给闪光灯充电并按该型号的说明进入升级模式。iT32 可以关机后按住 SET，再插入 USB。
2. 在 Godox G3 V1.1 或更新版打开对应输出目录的 BIN。更新完成后设备仍显示它的官方基础版本号。
3. iT32 装 X5 后进入主控 `Gr`。如果原厂主控列表是 M／A／B／C，向下滚到 D。点 D 左侧组名切换 OFF／TTL／M，拨轮选中后按 SET 调整，触屏也可以用两侧加减和滑条。TTL 的加减调整闪光曝光补偿。
4. 如需恢复，重新进入升级模式并用 G3 选用官网原包中的原厂 BIN。

[神牛固件与 iT32 刷写说明](https://www.godox.com/firmware-flash)

## 验证范围

电脑端运行了原厂指令、界面构造、拨轮写回、黄色条和无线协议。iT32 的模拟热靴测光响应能为 D 单独生成无线功率指令。V100N 的五个接收组均通过模拟收包和触发。AD200 Pro II 检查了五种灯头配置的定时路径以及两处无线命令入口。

刷写接受度、实际光量和各相机与接收灯组合的 TTL 测光效果仍需实机验证。新增档的定时值来自相邻原厂档位的外推。频闪、高速同步和单独使用 X5 时的低功率控制未做实机验证。技术复现和给 AI 的操作说明见 [AGENTS.md](AGENTS.md)。

复现基础字节、拨轮和时序回归检查

```powershell
python -m pip install unicorn==2.1.4
python verify.py .\originals
```

`originals` 是存放三个官网 ZIP 的目录。
