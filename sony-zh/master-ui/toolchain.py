"""Core toolchain, ELF/cave linker, Image patcher, and CJK glyph dictionary."""

"""Rebuild the master UI from the byte-verified native-OFF release."""

import hashlib, json, os, re, struct, subprocess, sys, tempfile
from pathlib import Path

if not __debug__ or sys.flags.optimize:
    raise RuntimeError("Firmware checks require normal Python execution without -O or -OO")


def require(condition, detail):
    if not condition:
        raise RuntimeError(f"Firmware check failed for {detail}")


H = Path(__file__).resolve().parent
SRC = H.parent
V = SRC.parent / "V100/source/multi-layout02"
sys.path.insert(0, str(SRC))
from elf import branch, branch_target, contents, iter_sections
from linkbuild import RMAP as BASE_RMAP, decode
from packfont import optimal
from local import fix_local
from words import labels, encoded_entries

import v100_abi as VABI
from v100_abi import TEST, LOCAL, STROBE, KEEP, SCROLL_BY, INVALID
from provenance import pinned, manifest, check_glyphs, source_digest

parents = pinned()
cfg = json.loads((V / "mounts.json").read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
word = lambda a: struct.pack("<I", a)
import shutil, importlib.util

zig = os.environ.get("IT32_ZIG") or shutil.which("zig")
if not zig:
    package = importlib.util.find_spec("ziglang")
    if not package:
        raise RuntimeError("Set IT32_ZIG or install Zig 0.16.0")
    zig = str(Path(package.origin).parent / "zig")

# Test7/source/glyph.c and glyphR.c share a fixed scratch end with the
# master decoder. Growing its buffer moves the preceding edit/wheel state.
PARENT_GLYPH_BYTES = 480
IT_GLYPH_BYTES = 768


class Image:
    def __init__(self, name):
        self.name = name
        self.source = source_digest()
        self.baseline, self.protected = manifest(name)
        self.data = (SRC / "build" / name).read_bytes()
        require(sha(self.data) == parents[name], f"{name} parent SHA-256")
        self.out = bytearray(self.data)
        self.it = name.startswith("it/")
        self.base = 0x800C000 if self.it else 0x8008000
        self.limit = 0xA0000 if self.it else 0xB8000
        self.edits = []
        self.pool = []
        self.fonts = []

    def read(self, a):
        return struct.unpack_from("<I", self.data, a - self.base)[0]

    def write(self, a, b, info, old=None):
        i = a - self.base
        j = i + len(b)
        if not 0 <= i < j <= self.limit:
            raise RuntimeError(f"{self.name} {info} outside patch region at {a:#x}")
        if old is not None and self.data[i:j] != old:
            raise RuntimeError(
                f"{self.name} {info} at {a:#x} expected {old.hex()}, got {self.data[i:j].hex()}"
            )
        for lo, hi, previous in self.edits:
            if i < hi and j > lo:
                raise RuntimeError(f"{self.name} {info} at {a:#x} overlaps {previous}")
        self.edits.append((i, j, info))
        self.out[i:j] = b

    def space(self, a, b):
        a = (a + 3) & ~3
        require(a < b and all(b <= l or a >= h for l, h in self.pool), self.name)
        self.pool.append((a, b))

    def compress(self, f, n, glyph):
        desc = self.read(f + 16)
        p, g = self.read(desc), self.read(desc + 4)
        stride = 16 if self.it else 8
        require((
            self.read(f + 4) == glyph | 1
            and self.data.count(word(p)) == self.data.count(word(desc)) == 1
        ), self.name)
        idx = bytearray(self.data[g - self.base : g - self.base + stride * n])
        end = 0
        packed = bytearray()
        for j in range(n):
            k = j * stride
            if self.it:
                off, _, x, y = struct.unpack_from("<IIHH", idx, k)
            else:
                off, x, y = struct.unpack_from("<IBB", idx, k)
            size = (x * y + 1) // 2
            require(off & 0xFFFFF == end and size <= (IT_GLYPH_BYTES if self.it else 404), self.name)
            if not size:
                continue
            raw = self.data[p - self.base + end : p - self.base + end + size]
            z = optimal(raw)
            require(decode(z) == raw, self.name)
            struct.pack_into("<I", idx, k, off - end + len(packed))
            packed += z
            end += size
        require(p + end <= g and len(packed) < end, self.name)
        self.write(g, idx, "glyph offsets")
        self.write(p, packed, "glyph data")
        self.space(p + len(packed), p + end)
        self.fonts.append(f)

    def finish(self, folder, syms):
        v100s = (not self.it) and self.name.endswith("V100S_V1.06.bin")
        if self.it:
            self.out[0xE1000:0xE1010] = hashlib.md5(self.out[:0xE1000]).digest()
            require((
                self.out[0xA8000:0xC1000] == self.data[0xA8000:0xC1000]
                and self.out[0xCB000:0xE1000] == self.data[0xCB000:0xE1000]
                and self.out[0xE1010:] == self.data[0xE1010:]
            ), self.name)
        elif v100s:
            require(self.out[0xB8000:0xF0000] == self.data[0xB8000:0xF0000], self.name)
        else:
            require(self.out[0xB8000:] == self.data[0xB8000:], self.name)
        require(len(self.out) == len(self.data), self.name)
        require(source_digest() == self.source, "source changed during build")
        if self.it:
            check_glyphs(self.name, self.edits)
        for lo, hi, tag in self.baseline["edits"]:
            if tag in self.protected:
                if self.it:
                    lo, hi = int(lo, 16) - self.base, int(hi, 16) - self.base
                require(self.data[lo:hi] == self.out[lo:hi], (self.name, tag))
        path = folder / self.name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(self.out)
        extra = {}
        if self.it:
            extra["x5n_sha256"] = sha(self.out[0xA0000:0xA8000])
            extra["x5s_sha256"] = sha(self.out[0xC1000:0xCB000])
        elif v100s:
            extra["v100s_sub_sha256"] = sha(self.out[0xF0000:])
        meta = dict(
            source_sha256=self.source,
            parent=sha(self.data),
            output=sha(self.out),
            flash=self.flash,
            symbols=syms,
            edits=sorted(self.edits),
            **extra,
        )
        path.with_suffix(".json").write_text(json.dumps(meta, indent=2) + "\n")
        print(path.name, meta["output"], flush=True)


def link(img, t, files, defs, entry, inc=()):
    cc = [
        zig,
        "cc",
        "-target",
        "thumb-freestanding-eabi",
        "-mcpu=cortex_m4",
        "-Oz",
        "-moutline",
        "-g",
        "-ffreestanding",
        "-fno-builtin",
        "-fno-stack-protector",
        "-nostdlib",
        "-fno-unwind-tables",
        "-ffunction-sections",
        "-fdata-sections",
        "-Wno-deprecated-non-prototype",
        "-I.",
        *inc,
    ]

    def run(*params):
        subprocess.run(cc + list(params), cwd=t, check=True)

    # Static frame ceilings measured with the pinned Cortex-M4 -Oz build.
    # These cover our interrupt and radio entries, not native callees.
    limits = ({"direct_ev": 16, "multi_rf": 64, "multi_restore": 40} if img.it
              else {"ltdc_irq": 8})
    objs = []
    for f in files:
        obj = Path(f).stem + ".o"
        usage = t / (obj + ".su")
        flags = ["-Xclang", "-stack-usage-file", "-Xclang", str(usage)] if Path(f).suffix == ".c" else []
        run(*flags, "-c", f, "-o", obj)
        if flags:
            for line in usage.read_text().splitlines():
                location, size, kind = line.split("\t")
                fn = location.rsplit(":", 1)[-1]
                if fn in limits:
                    require(kind == "static" and int(size) <= limits.pop(fn), (img.name, line))
        objs.append(obj)
    require(not limits, (img.name, "missing stack records", limits))

    def assemble(body):
        (t / "link.ld").write_text(
            "".join(f"{k} = {v:#x};\n" for k, v in defs.items())
            + "SECTIONS {\n"
            + body
            + "\n/DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.note*) } }"
        )
        run(
            "-Wl,--no-gc-sections",
            "-Wl,-e," + entry,
            "-Wl,-T,link.ld",
            *objs,
            "-o",
            "master.elf",
        )

    def sections(f):
        for name, k, _ in iter_sections((t / f).read_bytes()):
            if k[2] & 2 and k[5]:
                yield name, k[5]

    keys = sorted(
        set(
            k
            for f in objs
            for k, n in sections(f)
            if k.startswith((".text", ".rodata"))
        )
    )
    # Size all sections within Thumb branch range of native Flash. A
    # zero-based sizing link adds veneers absent from the final image.
    origin = f". = {img.base:#x};\n"
    assemble(origin + "".join(f".link{i} : {{ *({k}) }}\n" for i, k in enumerate(keys)))
    parts = sorted(
        [(n, keys[int(k[5:])]) for k, n in sections("master.elf")], reverse=True
    )
    print(
        img.name,
        sum(n for n, k in parts),
        "/",
        sum(h - a for a, h in img.pool),
        parts[:3],
        flush=True,
    )

    # Byte arrays need no padding when placed after the aligned sections.
    def packed(name):
        return img.it and name.removeprefix(".rodata.ch").isdigit()

    # iT32 has dozens of small disjoint flash ranges. Pin the largest remaining
    # section that fits, then fill its tail with a bounded subset of smaller ones.
    if img.name.startswith("it/iT32/"):
        alloc = {}
        remaining = parts.copy()
        ranges = [(h - a, a) for a, h in img.pool]
        for size, a in sorted(ranges):
            choices = {}
            for n,k in remaining:
                w = n if packed(k) else (n+3)&~3
                if w > size:
                    continue
                if not choices:
                    choices[w] = [(n,k)]
                else:
                    for total, items in list(choices.items()):
                        if total+w <= size and total+w not in choices:
                            choices[total+w] = items + [(n,k)]
                if size in choices:
                    break
            alloc[a] = choices[max(choices)] if choices else []
            for item in alloc[a]:
                remaining.remove(item)
        require(not remaining, remaining)
    else:
        alloc = {a: [] for a, h in img.pool}
        for n, k in parts:
            fits = [
                (h - a - sum(v if packed(key) else (v + 3) & ~3 for v, key in alloc[a]), a)
                for a, h in img.pool
            ]
            require(max(fits)[0] >= n, (n, k, sum(v for v, a in fits), sorted(fits)[-4:]))
            a = min((v, a) for v, a in fits if v >= n)[1]
            alloc[a].append((n, k))
    assemble(
        "".join(
            f".link{a} {a:#x} : {{ "
            + "".join(
                "*(%s) " % k
                for n, k in sorted(alloc[a], key=lambda item: packed(item[1]))
            )
            + "}\n"
            for a in sorted(alloc)
            if alloc[a]
        )
    )
    chunks, syms = contents(t / "master.elf")
    tails = [h - a - len(chunks.get(a, b"")) for a, h in img.pool]
    img.flash = dict(used=sum(map(len, chunks.values())), free=sum(tails), max_tail=max(tails))
    print(f"{Path(img.name).stem.split('_')[0]} master UI free Flash {sum(tails)} bytes, "
          f"largest tail {max(tails)} bytes")
    for a, h in img.pool:
        blob = chunks.pop(a, b"")
        require(len(blob) <= h - a, img.name)
        img.write(a, blob.ljust(h - a, b"\xff"), "master UI")
    require(not chunks, img.name)
    return syms


def dictionary(t):
    chars = ""
    glyphs = []
    for line in (H / "subset.hex").read_text().splitlines():
        k, v = line.split(":")
        chars += chr(int(k, 16))
        glyphs.append(bytes.fromhex(v))
    mapping = {
        k: v
        for k, v in labels.items()
        if k not in ("AUTO", "Auto", "Multi", "MULTI", "ALL")
    }
    mapping["Zoom"] = "焦距"  # Master UI only. Preserve the native-OFF parent table.
    mapping["Pick"] = "\ue100\ue101"
    # Keep only glyphs reachable from the current translation table and ZoomAuto.
    needed = set("".join(mapping.values()) + "AUTO")
    glyphs = [g for c, g in zip(chars, glyphs) if c in needed]
    chars = "".join(c for c in chars if c in needed)
    step = mapping.pop("Step")
    parts = encoded_entries(mapping, chars)
    widths = [{50: 20, 61: 22, 72: 24, 85: 26, 113: 30}[len(g)] for g in glyphs]
    # Pack only the ink rectangle. Keep the original advance and bearing so
    # trimming blank margins does not move the glyph on screen.
    metrics = []
    for i, (g, w) in enumerate(zip(glyphs, widths)):
        bits = "".join(f"{v:08b}" for v in g)[:w*w]
        ink = [(j % w, j // w) for j, v in enumerate(bits) if v == "1"]
        xs, ys = zip(*ink)
        left, top = min(xs), min(ys)
        right, bottom = max(xs)+1, max(ys)+1
        cropped = "".join(bits[j*w+left:j*w+right] for j in range(top, bottom))
        glyphs[i] = int(cropped + "0" * (-len(cropped) % 8), 2).to_bytes((len(cropped)+7)//8, "big")
        # ui.c metric(): 5-bit ink width, 4-bit height above 16, two
        # 2-bit bearings and 3 bits for the even advance from 16 to 30.
        width, height, bearing = right - left, bottom - top, w - bottom
        require(0 < width < 32 and 16 <= height < 32 and 0 <= left < 4 and
                0 <= bearing < 4 and 16 <= w <= 30 and w % 2 == 0, (chars[i], "glyph bounds"))
        m = width | ((height - 16) << 5) | (left << 9) | (bearing << 11) | ((w - 16) << 12)
        require((m & 31, 16 + ((m >> 5) & 15), (m >> 9) & 3, (m >> 11) & 3, 16 + 2 * (m >> 13))
                == (width, height, left, bearing, w), (chars[i], "metric round trip"))
        metrics.append(m)
    require(len(metrics) == 84, "master translation glyph count")
    parts.append(b"ZoomAuto\0" + bytes(36 + chars.index(c) for c in "AUTO") + b"\0")

    def block(name, data, dtype="uint8_t"):
        return f"static const {dtype} {name}[]={{" + ",".join(map(str, data)) + "};\n"

    code = (
        f"#define FIRST 36\n#define TOTAL {len(chars)}\n#define GROUP_END {sum(map(len, parts[:2]))}\n"
        + block("step_zh", [36 + chars.index(c) for c in step] + [0])
        + block("metrics", metrics, "uint16_t")
        + block("words", b"".join(parts) + b"\0")
    )
    for i, g in enumerate(glyphs):
        code += block("ch" + str(i), g)
    code += (
        "static const uint8_t*const chars[]={"
        + ",".join("ch" + str(i) for i in range(len(chars)))
        + "};\n"
    )
    (t / "texts.h").write_text(code)


# All Test7 payload pools, including padding, verified by Test7/source/build.py.

def _sony_clamp_tramp(divmod_va):
    # Cortex-M0 tail-call clamp: r0 = min(r0, 80) then jump to __aeabi_uidivmod.
    # 00: cmp r0, #80 (50 28)
    # 02: bls +0      (00 d9) -> 06
    # 04: movs r0,#80 (50 20)
    # 06: ldr r3,[pc,#4] (01 4b) -> Align(06+4,4)+4 = 0c
    # 08: bx r3       (18 47)
    # 0a: nop         (c0 46)
    # 0c: .word divmod_va | 1
    return bytes.fromhex("502800d95020014b1847c046") + struct.pack("<I", divmod_va | 1)


