# 神牛闪光灯低功率固件补丁

将下列型号的**常规手动闪光**档位延伸到 1/1024。1/256 和 1/512 都可选。iT32 和 V100 的黄色功率条随档位移动，1/1 最长，1/1024 最短。进度条按曝光档位等距显示，实际光量需要实测。

| 型号 | 官网基础版本 | 改动 |
| --- | --- | --- |
| iT32 | V1.18 普通版 | X5 C、Cm、N、S、F、O、L 共用灯体固件。主控和被控均扩展为 A～F、0～9。新增主控组仅手动和关闭。 |
| V100C | V1.11 | 主控和被控均扩展为 A～F、0～9。原厂 A～E 保留各自的模式，新增主控组仅手动和关闭。 |
| V100N／S／F／O | V1.05／V1.06／V1.03／V1.04 | 主控保留本机 M。主控和被控均扩展为 A～F、0～9，新增主控组仅手动和关闭。 |
| AD200Pro II | V1.05 | 常规手动灯体和无线接收档位。扩大灯头配置中的常规手动限幅和时序查表。 |

神牛官网下载页提供原厂 ZIP 和 G3。这个仓库提供补丁源代码和验证方法，可从对应原包复现更新文件。V100 每个卡口使用各自对应的原厂版本及补丁。 [iT32](https://godox.com/product-e/iT32-X5.html) · [V100](https://godox.com/product-b/Flash/V100.html) · [AD200 Pro II](https://godox.com/product-b/Flash/AD200ProII.html) · [G3](https://cn.godox.com/firmware-G3/)

## 生成更新文件

Windows PowerShell 示例。输入可用官网 ZIP 或从中解压的 BIN。程序按 SHA-256 识别原始镜像。

```powershell
python -m pip install -r requirements.txt
python patch.py it32 --input .\Godox_iT32_V1.18.zip --output .\out\it32
python patch.py v100c --input .\Godox_Firmware_V100C_V1.11.zip --output .\out\v100c
python patch.py v100n --input .\Godox_Firmware_V100N_V1.05.zip --output .\out\v100n
python patch.py v100s --input .\Godox_Firmware_V100S_V1.06.zip --output .\out\v100s
python patch.py v100f --input .\Godox_Firmware_V100F_V1.03.zip --output .\out\v100f
python patch.py v100o --input .\Godox_Firmware_V100O_V1.04.zip --output .\out\v100o
python patch.py ad200proii --input .\Godox_AD200ProII_V1.05.zip --output .\out\ad200proii
```

每个输出目录有原厂命名的 BIN 和 `patch-report.json`。报告包含输入、输出哈希和每处字节修改。当前产物应对应以下 SHA-256。

| 文件 | SHA-256 |
| --- | --- |
| `iT32_V1.18.bin` | `cdbd7650550f8eccba08e2d80af466c0d5cfda3c37a4e589fc37005f2ec80cce` |
| `V100C_V1.11.bin` | `7d325223f4af4e8ba3d811e90031131852b746859e73bf289cce944677c8d79b` |
| `V100N_V1.05.bin` | `3eeb9a51ed38626803d3b082ea14ff560247a9ae88f7ae339193c3969b643bd0` |
| `V100S_V1.06.bin` | `1fccbdf11a98632bd4e9660cb76f404f48fb023620f11ee32d878903081093fb` |
| `V100F_V1.03.bin` | `9c0fd32ed8aff9bb6fc446284d9e0621e06adf2e22efa4ec6f45517d022bd148` |
| `V100O_V1.04.bin` | `ea784f8528c9a5478ac8ce44e3898cdfd1deed390a41042d9149e90b546e7d8d` |
| `AD200ProII_V1.05.bin` | `804059f9b2c13ab68420bd52174744866699885ee3ee7aad7b220aa85d9319bb` |

## 刷写和使用

卡口、刷写步骤、组别选择、功率调节和实机验证范围见 [使用与刷写说明](使用与刷写说明.md)。

## 验证范围

电脑端仿真覆盖主控组名点按、F／0～9 切换、组名字形和选中边框像素、滑块两端、黄色进度条、组别地址、接收定向与广播触发，以及被控组别和频道设置恢复。iT32 另复查了单机、被控和主控之间的原厂转场。AD200 Pro II 检查了五种灯头配置的定时路径及两处无线命令入口。

刷写接受度、实际光量和各相机与接收灯组合的 TTL 测光效果仍需实机验证。新增档的定时值来自相邻原厂档位的外推。频闪、高速同步和单独使用 X5 时的低功率控制未做实机验证。技术复现和给 AI 的操作说明见 [AGENTS.md](AGENTS.md)。

复现基础字节、拨轮和时序回归检查

```powershell
python -m pip install unicorn==2.1.4
python verify.py .\originals
```

`originals` 是存放七个官网 ZIP 的目录。
