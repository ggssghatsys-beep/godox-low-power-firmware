# iT32 V1.18 联调优化版

从主控顶部下拉，点「联调」进入选组页。选好组后进入数值页，通过 All 或 Select 调整整体或选中组。按实体 MENU 可按原方式打开快捷菜单。

从联调数值页上滑回主控后，再下拉会直接返回数值页，保留选组和调整值。数值页跟随手指滑入，短拉取消后仍可再次下拉。从快捷菜单直接点「联调」时仍进选组页。

已用固件界面逐帧核对下拉、取消及重复返回。选组页进入待机后偶发自动亮屏仍在排查。

## 重建

需要 Python 3、Zig 0.16.0 和[循环拨轮版基线 ZIP](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/download/it32-v1.18-group-ring/Godox-iT32-V1.18-Presets-Continuous-Group-Ring.zip)。可以直接使用该 ZIP。其内部 BIN 的 SHA-256 为 `650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb`。

在本目录执行以下命令。输出路径须为新文件。

```sh
python build_zoom_step.py Godox-iT32-V1.18-Presets-Continuous-Group-Ring.zip rebuilt.bin --zig /path/to/zig
```

此版本的 BIN SHA-256 为 `774a913f329cbc7f0c51e108b27258b7ac806379ce30099c02c423470d962604`。

## 字形许可

联调标签和跟随整机待机标签的字形分别来自 Source Han Sans 和 Noto Sans SC。随附 [Source Han Sans OFL](OFL-Source-Han-Sans.txt) 和 [Noto Sans SC OFL](OFL-Noto-Sans-SC.txt)。
