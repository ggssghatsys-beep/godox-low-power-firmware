#!/bin/sh
set -eu
D="$PWD"
f=iT32_V1.18.bin
python early/iT32/source/build_release.py --input "$1/$f" --output "origin/$f"
cd origin
mkdir -p toolchain/ziglang
ln -s "$IT32_ZIG" toolchain/ziglang/zig
python -m zipfile -c ring.zip "$f"
python drawer50/release/src/build_zoom_step.py ring.zip drawer50/menu2.bin --zig "$IT32_ZIG" --selective-radio
python space50-impl/build.py drawer50/menu2.bin space50-impl/menu2-space50.bin --zig "$IT32_ZIG"
python sr-iteration/make_payload.py
python dec-ui/integrate.py dec-ui/r2
for name in step-nonmaster multi-ext-rf multi-ext-ui idle-fast idle-lean idle-groups; do
    python "$name/rebuild.py"
done
python multi-ext-integration/merge.py multi
python idle-lean/build.py "multi/$f" idle --groups
