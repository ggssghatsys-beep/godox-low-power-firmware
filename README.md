# 神牛闪光灯低功率固件补丁

将下列型号的**常规手动闪光**档位延伸到 1/1024。1/256 和 1/512 都可选。iT32 和 V100 的功率条随档位移动，1/1 最长，1/1024 最短。无线主控的手动行沿用本机原厂的深色底、进度轨道和白／黄选择框，实际光量需要实测。

**旧版 V100N 有实机开机黑屏反馈。** 请停用 SHA-256 以 `29b4c021` 开头的测试镜像。这一版改写了原厂辅助芯片更新时会发送的数据。恢复步骤和原厂文件的识别方法见[使用与刷写说明](使用与刷写说明.md)。

| 型号 | 官网基础版本 | 改动 |
| --- | --- | --- |
| iT32 | V1.18 普通版 | X5 C、Cm、N、S、F、O、L 共用灯体固件。主控和被控均扩展为 A～F、0～9。新增主控组仅手动和关闭，正常关机后记住各组模式与功率。 |
| V100C | V1.11 | 主控和被控均扩展为 A～F、0～9。原厂 A～E 保留各自的模式，新增主控组仅手动和关闭。 |
| V100N／S／F／O | V1.05／V1.06／V1.03／V1.04 | 主控保留本机 M。主控和被控均扩展为 A～F、0～9，新增主控组仅手动和关闭。 |
| AD200Pro II | V1.05 | 常规手动本机和无线接收支持 1/1024。屏幕可用分数或十进制显示功率，低于 1/512 时在闪光持续时间前标出约号。 |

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
| `iT32_V1.18.bin` | `5f4eabbd7860d8e6715512c229786fd5a685d54e1cbfaf7051476423f10d1935` |
| `V100C_V1.11.bin` | `2c13b9dc3e4e487bd31696c99436c3b22e52b0b318c346ec1e7a6888ea6e0321` |
| `V100N_V1.05.bin` | `f4136cedc0b3fb0cc0faa48b0a0560b26e71dc7663c4d4c5a5b19cf97c67c092` |
| `V100S_V1.06.bin` | `12a3e4934e54f84f4b53beff97a1daefe60a902309f92dda4e4873bb98d66d0c` |
| `V100F_V1.03.bin` | `495177170cbdd9d9417f84529e6e386af369d2a510d6b95781c91986ee71126c` |
| `V100O_V1.04.bin` | `8088e604548b55c03c5501976aa163788e3f50e5935aec3e3483758360b3e524` |
| `AD200ProII_V1.05.bin` | `fe51e4785d025568df29958f54a13371efaed2c814fcdc2436dbccbdec16eabc` |

## 刷写和使用

卡口、刷写步骤、组别选择、功率调节和实机验证范围见 [使用与刷写说明](使用与刷写说明.md)。

AD200Pro II 在非高速同步的 M 档有两种功率刻度。1/512 对应 1.0，1/1024 对应 0.0。十进制数字表示相对于全功率的档位。屏幕下方的 `t0.1` 表示闪光持续时间，单位为秒。在 1/1024 档，按原厂曲线外推的 H200 II 读数为 `≈1/30427`，H200J II 为 `≈1/18352`。新增档位的实际闪光持续时间与输出能量仍需光电实测。[神牛 AD200Pro II 说明书](https://www.godox.com/static/upload/file/20240928/1727492626664516.pdf)

## 验证范围

电脑端检查主控组名点按、组名字形、边框像素、滑块两端，以及被控组色和设置恢复。V100 的辅助固件回归测试执行原厂更新程序，模拟辅助芯片应答，核对 512 个 64 字节数据包、每 1 KiB 校验和及整页校验和。无线测试采集主控写入射频芯片发送缓冲的地址和触发指令，再把这些字节送入被控固件检查响应。AD200 Pro II 检查了五种灯头配置的定时路径及两处无线命令入口。

刷写接受度、实际光量和各相机与接收灯组合的 TTL 测光效果仍需实机验证。新增档的定时值来自相邻原厂档位的外推。频闪、高速同步和单独使用 X5 时的低功率控制未做实机验证。技术复现和给 AI 的操作说明见 [AGENTS.md](AGENTS.md)。

复现基础字节、拨轮和时序回归检查

```powershell
python -m pip install unicorn==2.1.4
python verify.py .\originals
```

`originals` 是存放七个官网 ZIP 的目录。
