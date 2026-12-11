# V100 RC9 阶段候选源码与复建

[五口固件与验证范围](../../experimental/rc9-preview/) · [GitHub Release](https://github.com/ggssghatsys-beep/godox-low-power-firmware/releases/tag/v100-five-mount-rc9-preview)

## 从公开基线重建五个 BIN

基线是修复下拉菜单造型灯按钮的提交 **`4f1d807`**。完整提交 ID、五个输入和五个输出的 SHA-256 均在 [release.json](release.json)。复建工具校验整个输入及每段待替换原字节，再输出与发布资产字节一致的镜像和 `SHA256SUMS.txt`。这一步只需要 Python 3.9+ 和该提交中的五个原 BIN。

```sh
mkdir -p rc9-base
git archive 4f1d807 V100 | tar -x -C rc9-base
python3 V100/source/rc9-preview/rebuild.py --base-dir rc9-base/V100 --out-dir rc9-rebuilt
```

## 重新编译补丁源码

[compile/](compile/) 含实际送入编译器的逐卡口 C 和 Thumb 汇编、链接脚本和 [编译命令](compile/recipes.json)。它涵盖主控高亮及 Zoom、造型灯和共用初始化、新版联调与功率上限，以及 Nikon RC9 最后一层。预处理后的源文件包含该构建实际使用的头文件及常量，因此可以在独立目录重新链接。

使用发布时的 **Apple clang 21.0.0** 和 **Zig 0.16.0** 可以复核每组 ELF 的实际装载段。校验覆盖段地址和机器码。上面的五口整包复建另外包含已确定的较早改动、原厂资源与位图重排，因此重编这些源码段和生成完整 BIN 各有独立入口。

```sh
python3 V100/source/rc9-preview/verify_compilation.py --clang clang --zig zig
```

[reference/](reference/) 保存便于阅读的源实现。造型灯和联调共用初始化的实际编译版本在对应卡口的 `compile/lamp-*` 和 `compile/sync-*`。字体重排方法位于 `reference/font_compaction.py`。机器级补丁、位图重排数据与原厂保护区均由完整镜像的校验值验收。

[验证记录](verification.json) 绑定到五个发布 SHA-256。N 口 BIN 使用用户实测确认的 RC9 成品。C、S、F、O 使用仿真与原生 LCD 回放，索尼还核对了 101 档半按快门状态。C、S、F、O 的其他页面仍在逐项与 N 口对照。
