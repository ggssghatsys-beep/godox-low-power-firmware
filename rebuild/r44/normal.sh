set -eu
P="$PWD"; S="$P/early/iT32/source"
mkdir -p steps/iT32; cd steps
f=iT32/iT32_V1.18.bin
python "$S/preset-page/build.py" "$P/普通造型.bin" "$f" --zig "$IT32_ZIG"
cp "$f" preset-page.bin
python "$S/rebuild/build.py" duplex preset-page.bin ttl-duplex.bin
python "$S/ttl-duplex/menu-step/build.py" ttl-duplex.bin step.bin
python "$S/quick-select/build.py" step.bin quick.bin --zig "$IT32_ZIG"
python "$S/hss-display/build.py" quick.bin hss.bin --zig "$IT32_ZIG"
python "$S/rebuild/build.py" role hss.bin role-cycle.bin
cp role-cycle.bin "$f"
for n in halfshutter-wake ttl-godox standby-fix charge-standby mounted-idle; do
python "$S/$n/build.py" --base "$f" --output "$n.bin"
cp "$n.bin" "$f"
done
cp "$f" "$P/early/iT32R/source/upstream/$f"
cp "$f" "$S/x5-gr-test3/mounted.bin"
cd "$S/x5-gr-test3"
python prepare.py
python build.py
