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
| `iT32_V1.18.bin` | `3db2f7f038fd153cdc2bca804f9ce82af2074d15f92091a913d68f0d49e012f7` |
| `V100C_V1.11.bin` | `29d50a27afbcf168fd9d3a0af881668afad9aef82b5a236f05b01e71b34fc8af` |
| `V100N_V1.05.bin` | `29b4c021187ad3d59a457f8ddee4cfb2782c423e09cfe769403e41f8e7323c9b` |
| `V100S_V1.06.bin` | `5055a965e0f577296e9fa37bf55f7d641fc9d2152d667385e30dc23d84d097b2` |
| `V100F_V1.03.bin` | `5624398acc5329f5206c22e5d3a09b2f273770775caca6941adedbc99332e2dc` |
| `V100O_V1.04.bin` | `168058f55fc48916d7a173d037697207248a8d38e4c1a974edd6154fcd19469d` |
| `AD200ProII_V1.05.bin` | `804059f9b2c13ab68420bd52174744866699885ee3ee7aad7b220aa85d9319bb` |

## 刷写和使用

卡口、刷写步骤、组别选择、功率调节和实机验证范围见 [使用与刷写说明](使用与刷写说明.md)。

## 验证范围

电脑端仿真覆盖主控组名点按、数字组直选、组名字形、边框像素、滑块两端，以及被控组色和设置恢复。V100 五卡口用模拟射频芯片的输入引脚，采集主控写入芯片发送缓冲的 16 个地址和 TEST／手动快门触发指令，再把这些字节送入被控固件验证其响应。AD200 Pro II 检查了五种灯头配置的定时路径及两处无线命令入口。

刷写接受度、实际光量和各相机与接收灯组合的 TTL 测光效果仍需实机验证。新增档的定时值来自相邻原厂档位的外推。频闪、高速同步和单独使用 X5 时的低功率控制未做实机验证。技术复现和给 AI 的操作说明见 [AGENTS.md](AGENTS.md)。

复现基础字节、拨轮和时序回归检查

```powershell
python -m pip install unicorn==2.1.4
python verify.py .\originals
```

`originals` 是存放七个官网 ZIP 的目录。
