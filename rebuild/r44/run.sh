#!/bin/sh
set -eu
[ "$#" -eq 2 ] || { echo "用法：sh run.sh 原厂目录 新输出目录" >&2; exit 2; }
: "${IT32_ZIG:?请指定 Zig 0.16.0 绝对路径}"
export PYTHONDONTWRITEBYTECODE=1
D=$(cd "$(dirname "$0")" && pwd)
INPUT=$(cd "$1" && pwd)
python - "$INPUT" <<'CHECK'
import hashlib,sys
from pathlib import Path
if not __debug__:raise SystemExit('请关闭 Python 优化模式')
for name,digest in [('iT32_V1.18.bin','34667d1b2b9dabad7b368cd8c711ad56520b327eddf34e76273cef9985705dc2'),('iT32R_V1.02.bin','42292e1dc1b80e85564af0d586e7eab08a2c671a1c4a756e5d561f5b1a4ddb13')]:
    if hashlib.sha256((Path(sys.argv[1])/name).read_bytes()).hexdigest()!=digest:
        raise SystemExit(name+' 与项目固定的原厂输入不符')
CHECK
mkdir "$2"
W=$(cd "$2" && pwd)
python "$D/prepare.py" "$W"
cd "$W"
S=early/iT32/source
M=mid/sony-zh
R=early/iT32R/source
I=iT32_V1.18.bin
J=iT32R_V1.02.bin
mkdir -p "$R/stock" "$R/engineering" "$M/inputs/iT32" "$M/inputs/iT32R" "$M/inputs/iT32R-stock"
cp "$INPUT/$I" "$INPUT/$J" "$R/stock/"
sh "$D/origin.sh" "$INPUT"
python "$S/modeling-standby/build.py" "origin/idle/$I" 普通造型.bin --zig "$IT32_ZIG"
sh "$D/normal.sh"
python "$S/x5s-mode-test4/build_sony.py" "$S/x5-gr-test3/$I" steps/test4.bin
python "$S/x5-ttl-test5/build_test5.py" steps/test4.bin "$M/Test7/source/Test5.input"
(cd "$R" && python -m v8.build && python -m v8.x5)
cp "$R/engineering/v8/$J" "$M/inputs/iT32R-stock/iT32R_V1.02.input"
cp "$R/engineering/v8/X5/$J" "$M/inputs/iT32R/iT32R_V1.02.input"
(cd "$M/Test7/source" && python rebuild.py)
cp "$M/Test7/source/$I" "$M/inputs/iT32/iT32_V1.18.input"
mv "$M/radioR.S" radioR40.S
cp "$M/legacy/radioR.S" "$M/radioR.S"
python "$M/rebuild.py"
mv radioR40.S "$M/radioR.S"
python "$M/master-ui/build_master.py" 0 1
python late.py
python mid/iT32/source/r44/build.py R42 R44
