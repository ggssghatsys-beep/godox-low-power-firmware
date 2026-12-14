iT32 V1.18  /  X5 N 离机 TTL 通信修复 Test2
本地中间测试版本，未通过实机验证。仅刷 iT32 普通版灯体。沿用 Test1 的尼康选灯预闪修复。未改 X5 附件镜像、发射端、计时表或固定曝光补偿。

实测
机身固定快门、ISO、光圈，关闭自动 ISO，灯距和角度尽量一致，补偿置零。左列始终为自动跟随。先普通同步，再另测高速同步。
1. 右列神牛协议，分别拍机顶、分体。将 X5 N 装回后切精准线性协议，再拍机顶、分体。分体使用 A 组 TTL。记录每次拆下后的第一张和回电完成后的后续两张。
2. 对比四组照片主体亮度、同步及漏闪情况。若分体精准仍偏，可将左列临时改为仅原厂复拍作对照。
3. 出现异常可刷回 Test1。https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/it32-v1.18-x5n-selective-preflash-test1

改动与取舍
在 0x08096928 自动跟随接收路径分支至 0x08095E84，复用已有协议头字段。对于尼康品牌 2 的分组 E5 能量，不再把品牌切换为 1。保留尼康预闪修正、同步与接收等待。检查协议头与同步状态，仅在 TTL 下接受。取当前 X5 N 编码的逆映射，普通零点 59、高速零点 75。若同一精准协议头后有 B9，利用它消除量化歧义，冲突时保留 B9。因此正常成对包的最终计时有意与神牛协议一致，并未声称额外精度。缺 E5 或缺头而有 B9 时保留 B9，只有有效头和 E5 时尝试近似还原。未验证其他发射器或其他厂商的扩展协议。
X5 N 发射标志由回放指定。无线芯片、收发延迟、相机测光、回电、整机启动和实际出光未实测。C0 缺失后的连续触发已测；首次无 C0 时只验证能量包不误切品牌，完整首张预闪遇仿真未映射内存，未验收。模拟的 HSS 仅对比初始 PWM 及等待路径。不能保证原有偶发漏闪、高速同步异常已经解决。

构建与复查
Python 3 + keystone-engine 0.9.2 + unicorn 2.1.4。用 Test1 作为输入，保留其原名并放在另一目录。
python build_rx.py 路径/Test1.bin iT32_V1.18.bin
python verify_rx.py
python verify_rx.py 路径/Test1.bin
python link.py
可从普通版 55187af 的 iT32/iT32_V1.18.bin 重建两层并回归预闪
python verify_preflash.py 路径/普通版.bin
https://github.com/ggssghatsys-beep/godox-low-power-firmware/blob/55187af9f0c73fb167242d8e02583be0d7b05096/iT32/iT32_V1.18.bin
rx.log 与 before.log 记录两种同步及首次/追加预闪共 4 × 256 组分别对照。每行示例括号含品牌、能量、预闪修正、同步状态、暂存标志、接收倒计时，后面为剩余模拟字节、计时参数、表索引。frames.log 为模拟发包与接收状态。preflash.log 为选灯预闪回归。
