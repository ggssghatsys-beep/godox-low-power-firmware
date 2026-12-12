# V100 RC9 实体 MENU 键修正版

修复单独开灯时机顶和从属模式下，按实体键可能无法打开菜单的问题。旧版变焦返回逻辑结束后，按键处理函数把菜单页编号写进当前页，界面调度仍以功率页为目标。本版恢复各卡口原厂的目标页地址。C 口修改 1 字节，F、N、O、S 各修改 2 字节。没有新增 RAM、控件或定时器。保留 RC9 主控短按返回、右滑菜单、触控及热靴处理逻辑。未合并富士 Menu Test1 的主控及热靴实验改动。

## 重建与核验

在含历史提交 55187af9f0c73fb167242d8e02583be0d7b05096 的完整仓库内进入本目录，使用 Python 3.9 以上版本。请使用新的输出目录。

~~~sh
python build.py rebuilt
python -m pip install unicorn==2.1.4
python verify.py rebuilt
~~~

也可用 python build.py rebuilt INPUT_DIR 读取上版导航预览的五个 BIN。ports.json 记录基线、产物 SHA-256 和地址。原版导航源码保留在同级 rc9-navigation-preview 目录。

verify.py 在仿真内模拟无弹窗条件，检查机顶、从属的实体键回调旧错误、修正后的打开及返回请求。尼康直接跳页时检查调度入口参数。results.txt 记录相对 BIN 开头的偏移。仿真没有覆盖物理按键扫描和整机上电时序。实机仍需反复冷启动，检查首次按键、退出、再进入及下拉菜单。
