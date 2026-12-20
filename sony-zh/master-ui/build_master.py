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
from elf import branch, contents
from linkbuild import RMAP as BASE_RMAP, decode
from packfont import optimal
from local import fix_local
from words import labels, encoded_entries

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
        if self.it:
            self.out[0xE1000:0xE1010] = hashlib.md5(self.out[:0xE1000]).digest()
            require((
                self.out[0xA0000:0xE1000] == self.data[0xA0000:0xE1000]
                and self.out[0xE1010:] == self.data[0xE1010:]
            ), self.name)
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
        meta = dict(
            source_sha256=self.source,
            parent=sha(self.data),
            output=sha(self.out),
            flash=self.flash,
            symbols=syms,
            edits=sorted(self.edits),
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
        x = (t / f).read_bytes()
        o = struct.unpack_from("<I", x, 32)[0]
        s, n, j = struct.unpack_from("<HHH", x, 46)
        tabs = [struct.unpack_from("<10I", x, o + s * i) for i in range(n)]
        a = tabs[j][4]
        for k in tabs:
            if k[2] & 2 and k[5]:
                yield x[a + k[0] : x.index(0, a + k[0])].decode(), k[5]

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
        for size, a in sorted(ranges, key=lambda x: (x[0] < 64, x), reverse=True):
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
TEST7 = [
    (0x8083F70, 572),
    (0x8086820, 1096),
    (0x80783B8, 452),
    (0x8074E38, 236),
    (0x807B6AC, 372),
    (0x806E4D8, 4644),
    (0x8088998, 1172),
    (0x8079AE4, 2596),
    (0x8064820, 652),
    (0x8066E30, 1184),
    (0x8069BBC, 2372),
    (0x8078A54, 636),
]
# Thumb destinations decoded from the parents.json iT32 image. R uses the
# separate manifest-backed hooks below. Each tuple pins the opcode as well.
RADIO = {
    0x8027252: ("multi_gr_sync", 0x806a1a2, False),
    0x80274aa: ("multi_gr_periodic", 0x806a194, False),
    0x80272d0: ("multi_sync", 0x806a164, False),
    0x802761a: ("multi_periodic", 0x806a16e, False),
    0x80275fa: ("multi_rearm", 0x806a178, True),
    0x804fb6c: ("drawer_state", 0x806a1b8, False),
    0x808d518: ("queue6", 0x806a268, False),
    0x80a08f6: ("shoot6", 0x806a28e, True),
    0x8094000: ("fields6", 0x8064a68, False),
    0x8094004: ("save6", 0x80783b8, False),
    0x8094008: ("apply6", 0x8078c60, False),
    0x8094010: ("clear6", 0x809506c, False),
    0x809498c: ("aux6", 0x806a1ec, False),
    0x8090bcc: ("action6", 0x806a1fe, False),
    0x8090972: ("savemask6", 0x806a21e, False),
    0x809085a: ("toggle6", 0x806a234, False),
}

# File offsets in the five parents.json V100 images, including the Gr paint
# helper (first in each row) which must stay native.
MENU_HELPER = bytes.fromhex("023818bf01207047")
MENU_OFFSETS = {
    "C": (0x76a70, 0x77fe4, 0x78008, 0x78340, 0x79c3c, 0x7ad88, 0x7bddc, 0x7d208),
    "F": (0x76a5c, 0x77fdc, 0x78000, 0x79c28, 0x7adfc, 0x7bdc8, 0x7d2ec, 0x7d310),
    "N": (0x75f68, 0x774e8, 0x7750c, 0x79134, 0x79ad0, 0x7b2d4, 0x7c7f8, 0x7c81c),
    "O": (0x75d18, 0x7728c, 0x772b0, 0x78ee4, 0x79c4c, 0x7b084, 0x7c5a8, 0x7c5cc, 0xb4828),
    "S": (0x769ec, 0x77f6c, 0x77f90, 0x79bb8, 0x7ad8c, 0x7bd58, 0x7d27c, 0x7d2a0),
}


def menu_offsets(mount, data):
    hits = tuple(x.start() for x in re.finditer(re.escape(MENU_HELPER), data))
    if hits != MENU_OFFSETS[mount]:
        raise RuntimeError(f"V100{mount} unexpected menu helper offsets {list(map(hex, hits))}")
    return hits


# Test7 -> R equivalents. Keep linkbuild's shared table immutable and
# apply each translation once (some destinations are also source keys).
RMAP = {
    **BASE_RMAP,
    **{a: a - 0x78 for a in (
        0x8048330, 0x80483ec, 0x80486f4, 0x804f900, 0x8048540, 0x804e5a4,
        0x804e4b4, 0x804cbe6, 0x804b792, 0x804c0be, 0x804842c, 0x804854c,
        0x804d15c, 0x804feb0, 0x805005c, 0x804f844,
    )},
    **{a: a + 0x44 for a in (
        0x20001968, 0x20001ba8, 0x20001e98, 0x20001854, 0x200018a8, 0x200019e8,
        0x200019ec,
    )},
    **{a: a + 0x2 for a in (
        0x20000b18, 0x20000b1a, 0x20000afa, 0x20000b26,
    )},
    **{a: a - 0x3a0 for a in (
        0x807ecc8, 0x807bee4, 0x807a6e8,
    )},
    0x8020df0: 0x8020e80,
    0x8014982: 0x80148ee,
    0x801d860: 0x801d7f4,
    0x8059290: 0x8059214,
    0x20001058: 0x20001054,
}


# Phase 5 iT32 NATIVE call sites, using the Test7 addresses before relocation.
# R destinations are the same ones used by prepare_source, resolved only once.
IT_ROM = {
    "it_send": 0x8022dbc,
    "it_wait": 0x8036c28,
    "it_display": 0x8042f54,
    "it_invalidate": 0x804e398,
    "it_valid": 0x804e4b4,
    "scroll_y": 0x804d15c,
    "scroll_to": 0x804f844,
    "it_child": 0x804cbc0,
    "it_editing": 0x8048540,
    "it_focused": 0x804854c,
    "it_focus": 0x804842c,
    "it_clear_flag": 0x804c0be,
    "it_add_flag": 0x804b792,
    "it_refresh_local": 0x8059290,
    "it_set_style": 0x804f900,
}


def rom_calls(img, r):
    calls = {}
    for name, pc in IT_ROM.items():
        target = RMAP[pc] if r else pc
        require(img.base <= target < img.base + img.limit and
                all(not (a <= target < h) for a, h in img.pool), (name, "native destination"))
        # Both extremes must be reachable by direct Thumb BL without veneers.
        for site in (img.base, img.base + img.limit - 4):
            branch(site, target, True)
        calls[name] = target | 1
    return calls


def replace_once(text, old, new, file):
    if text.count(old) != 1:
        raise RuntimeError(f"{file} expected exactly one {old!r}")
    return text.replace(old, new, 1)


# Match whole address tokens only, leaving comments, strings and other
# constants unchanged. The scratch layout moves down by 768 - 480 bytes.
ADDRESS = re.compile(
    r'//[^\n]*|/\*.*?\*/|"(?:\\.|[^"\\])*"|\b(?P<addr>0[xX][0-9a-fA-F]{7,8})(?=[uUlL]*\b)',
    re.S,
)
SCRATCH = {a: a - (IT_GLYPH_BYTES - PARENT_GLYPH_BYTES) for a in (0x1000F670, 0x1000F6C0, 0x1000F710, 0x1000F720)}


def prepare_source(file, r):
    text = file.read_text()
    # live.c embeds two address operands inside quoted inline assembly.
    if r and file.name == "live.c":
        for address in (0x20000BE3, 0x20000AF9):
            text = replace_once(text, f'"ldr ip, ={address:#x}\\n"',
                                f'"ldr ip, ={RMAP[address]:#x}\\n"', file)
    if r and file.name == "quick.h":
        text = replace_once(text, "!PTR(0x1000fa78)", "!MEM8(0x1000fcda)", file)
    if file.name == "native.h":
        text = replace_once(text, "static int active_cap(",
                            "static __attribute__((noinline)) int active_cap(", file)
        for fn in ("label_font", "fill", "fill_opa", "label_font_align"):
            text = replace_once(text, f"static void {fn}(",
                                f"static __attribute__((noinline)) void {fn}(", file)
    if file.name in ("glyph.c", "glyphR.c"):
        guard = "if(n>{}-(unsigned)(d-base))return 0;"
        text = replace_once(text, guard.format(PARENT_GLYPH_BYTES),
                            guard.format(IT_GLYPH_BYTES), file)

    def relocate(match):
        if not match["addr"]:
            return match[0]
        address = int(match[0], 16)
        target = SCRATCH.get(address, RMAP.get(address) if r else None)
        return hex(target) if target is not None else match[0]

    return ADDRESS.sub(relocate, text)


def it(r, folder):
    path = ["iT32/iT32_V1.18.bin", "iT32R/iT32R_V1.02.bin"][r]
    img = Image("it/" + path)
    # Retained LVGL face used by digits.h. The sparse cmap maps 0..9 to
    # glyphs 4..13 in both pinned parents. Check baseline and advance.
    face = RMAP[0x807A6E8] if r else 0x807A6E8
    glyphs = img.read(img.read(face + 16) + 4)
    require(img.read(face + 8) == (3 << 16 | 33) and
            all(img.read(glyphs + 16 * i + 4) == 367 for i in range(4, 14)),
            f"{img.name} native digit metrics")
    # Pinned Gr draw_link_reset_button(void *, Area, int) and its 16x16 mask.
    reset, reset_size, arrow = (0x80A4DDC, 0x10E, 0x80A9F84) if r else (0x80A9700, 0x112, 0x80ABDEC)
    step = 0x802E9F0 - 32 * r
    drag = 0x80267BC + 4 * r
    # Reclaim only the replaced whole-stop paths, up to their join points.
    img.space(step + 4, step + 88)
    img.space(drag + 4, drag + 96)
    img.space(drag + 116, drag + 142)
    old = img.baseline["symbols"]
    edits = [(int(a, 16), int(b, 16), k) for a, b, k in img.baseline["edits"]]
    for a, b, k in edits:
        if k == "live group controls":
            img.space(a, b)
    # Remaining compressed glyph storage up to the first index, fixed parent images.
    lo, hi = (0x806EDE0, 0x806F484) if r else (0x8077978, 0x8077AD4)
    require(any(b == lo and k == "live group controls" for a, b, k in edits), img.name)
    require(any(a == hi and k == "glyph indices" for a, b, k in edits), img.name)
    img.space(lo, hi)
    if not r:
        # Unused tail of Test5's 516-byte receiver allocation at 0x80871cc.
        require(img.data[0x7B294:0x7B3D0] == b"\xff" * 316, img.name)
        img.space(0x8087294, 0x80873D0)
        require(img.data[0x89C0C:0x89D00] == b"\xff" * 244, img.name)
        img.space(0x8095C0C, 0x8095D00)
        img.space(0x8033248, 0x8033368)
        # Erased tail of the compressed OFF font, before its glyph table.
        require(img.read(img.read(0x807BEE4 + 16) + 4) == 0x807BD6C, img.name)
        require(img.data[0x6F950:0x6FD68] == b"\xff" * 1048, img.name)
        img.space(0x807B950, 0x807BD68)
        # Erased tails between pinned font tables and extension blocks.
        for a, end in [
            (0x808D0C8, 0x808D100), (0x808E7D8, 0x808E800), (0x8093FCC, 0x8094000),
            (0x8095FBC, 0x8096000), (0x80ABFA0, 0x80AC000),
            (0x808DF98, 0x808E000), (0x808DED8, 0x808DF20), (0x808DDDC, 0x808DE20),
            (0x807E7C0, 0x807EB4C),  # before 0x807ECC8 glyph indices at 0x807EB50
            (0x8084420, 0x80844E0),
            (0x808D244, 0x808D300), (0x808DA48, 0x808DB00),
            (0x808DB6C, 0x808DC00), (0x808F630, 0x808F6D4),
            (0x808FC8C, 0x808FD00), (0x808FF6C, 0x8090000),
            (0x8090F58, 0x8091000), (0x8092980, 0x8092A00),
            (0x8093B4C, 0x8093C00), (0x8095350, 0x8095400),
            (0x80977D4, 0x8097858), (0x809B298, 0x809B3A8),
        ]:
            require(img.data[a-img.base:end-img.base] == b"\xff" * (end-a), img.name)
            img.space(a, end)
        for a, n in TEST7:
            img.space(a, a + n)
    for f, n in (
        [(0x8084B5C, 2), (0x8087180, 15), (0x808F488, 16), (0x8092E74, 17)]
        if r
        else [
            (0x8087E68, 2),
            (0x807EECC, 3),
            (0x8084404, 3),
            (0x809B27C, 3),
            (0x809B4DC, 2),
            (0x8097AA4, 2),
            (0x8087BD0, 2),
            (0x8084EE8, 2),
            (0x809B17C, 16),
            (0x80A1C6C, 8),
        ]
    ):
        img.compress(f, n, 0x8047998 - 0x78 * r)
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        dictionary(t)
        files = [
            H / "live.c",
            SRC / "native.h",
            SRC / "flash_math.h",
            H / "digits.h",
            H / "wheel.h",
            H / "picker.h",
            H / "quick.h",
            H / "gesture.h",
            H / "zoom.h",
            H / "presets.h",
            SRC / "edit.h",
            H / ("rslots.h" if r else "slots.h"),
            SRC / ("radioR.S" if r else "Test7/source/radio.S"),
            SRC / ("glyphR.c" if r else "Test7/source/glyph.c"),
        ]
        for f in files:
            (t / f.name).write_text(prepare_source(f, r))
        syms = link(
            img,
            t,
            [
                "live.c",
                H / "ttl10.c",
                H / "ring.S",
                H / "ui.c",
                files[-2].name,
                files[-1].name,
            ],
            dict(
                **rom_calls(img, r),
                draw_link_reset_button=reset | 1,
                native_full_sync=(0x8027226 if r else 0x802723A) | 1,
                finished_rx=0x8026F09 if r else 0x8026F05,
                previous_rx=0x80AA005 if r else 0x808D875,
                linear_rx=0x809C2E1 if r else 0x809692D,
                pulseResume=drag + 97,
                localPulseResume=(0x802AE68 - 20 * r) + 97,
                returnY=0x804E618 if r else 0x804E690,
                original=old["original"] | 1,
                lv_tick_get=0x8053385 if r else 0x80533FD,
                it_lv_label_set_text=(0x804AB14 if r else 0x804AB8C) | 1,
                it_lv_label_set_text_fmt=(0x804AB92 if r else 0x804AC0A) | 1,
                it_lv_obj_set_style_text_color=(0x804FE74 if r else 0x804FEEC) | 1,
                it_lv_obj_set_style_text_font=(0x804FE8C if r else 0x804FF04) | 1,
            ),
            "liveTouch",
            [f"-DIS_R={r}", "-DMASTER_UI"],
        )
    for pc, target, name in [
        (0x8016434 if r else 0x80164D0, 0x804F738 if r else 0x80A3AB2, "drawer_build"),
        (0x801593E if r else 0x80159DA, 0x804F738 if r else 0x80A3AB2, "drawer_build"),
        (0x80555F2 if r else 0x805566A, 0x804F7CC if r else 0x804F844, "menu_scroll"),
    ]:
        img.write(pc, branch(pc, syms[name], True), name, branch(pc, target, True))
    pc = 0x80A7A42 if r else 0x80A3F82
    img.write(pc, branch(pc, syms["resumeDrawer"], True), "TX Settings return card",
              bytes.fromhex("a8790228"))
    # Native Gr scans just four rows. A missed extended row must never
    # scroll the power ring back to the stale OEM index.
    pc = 0x8015A26 if r else 0x8015AC2
    img.write(pc, bytes.fromhex("00bf00bf"), "Keep Gr ring on drawer entry",
              branch(pc, 0x804F738 if r else 0x804F7B0, True))
    if r:
        img.write(0x80A4436, bytes.fromhex("00bf00bf"), "Skip grid zero reset",
                  branch(0x80A4436, 0x80AA9C8, True))
        img.write(0x80A443E, bytes.fromhex("00bf"), "Keep final 162 scroll only", bytes.fromhex("b047"))
    else:
        # Restore the prologue's registers and tail-call the same bounds
        # helper for both TX modes. The local and RX paths still branch past it.
        img.write(0x80A5474, bytes.fromhex("bde87040") + branch(0x80A5478, syms["menu6"]),
                  "TX Step bounds relative to Preset", bytes.fromhex("107805f051fd28d1"))
    offset = syms["direct_rx"] - img.base
    require(img.out[offset : offset + 4] == bytes.fromhex("2de90f50"), img.name)
    rx = 0x802690E if r else 0x802690A
    img.write(
        rx,
        branch(rx, syms["direct_rx"]),
        "X3 F/O Direct EV",
        branch(rx, 0x80AA004 if r else 0x808D874),
    )
    # Three LVGL faces per verified parent, each with the same Thumb callbacks.
    faces = (0x808BE9C, 0x809871C, 0x8098A10) if r else (0x8091460, 0x809174C, 0x8092080)
    callbacks = sorted((a, b) for a, b, k in edits if k == "preset font callbacks")
    if callbacks != [(a, a + 8) for a in faces]:
        raise RuntimeError(f"{path} unexpected preset faces {callbacks}")
    original_callbacks = word(old["metric"] | 1) + word(old["bitmap"] | 1)
    for a, b, k in edits:
        if k == "preset font callbacks":
            img.write(a, word(syms["metric"] | 1) + word(syms["bitmap"] | 1), k, original_callbacks)
        if k in syms and k in (
            "liveDraw",
            "liveTouch",
            "liveEncoder",
            "start_edit",
            "translate",
            "maskR",
            "toggleR",
            "fieldsR",
            "saveR",
            "applyR",
            "baseRows",
            "extraRows",
            "hideRows",
            "showRows",
            "drawerR",
            "syncR",
            "periodicR",
            "rearmR",
            "multi_restore",
        ):
            bl = k not in (
                "liveEncoder",
                "translate",
                "maskR",
                "drawerR",
                "syncR",
                "periodicR",
            )
            img.write(a, branch(a, syms[k], bl), k, branch(a, old[k], bl))
    if r:
        for a, target, original in [
            (0x804FAF8, "transitionBeginR", 0x804B194),
            (0x804FCD0, "transitionEndR", 0x804B2A0),
        ]:
            img.write(a, branch(a, syms[target], True), target, branch(a, original, True))
        for a in (0x808ACD2, 0x8099EDC, 0x80A6196, 0x80A6E84, 0x80A8A20):
            img.write(a, branch(a, syms["leave_lamp"], True), "leave_lamp", branch(a, 0x80A6326, True))
    else:
        a = 0x802D69A
        img.write(a, branch(a, syms["leave_lamp"], True), "leave_lamp", bytes.fromhex("f4712820"))
    a = 0x8015B7A if r else 0x8015C16
    img.write(a, branch(a, syms["sync_target"], True), "sync_target", bytes.fromhex("d7f894c0"))
    if not r:
        for a, (k, original, bl) in RADIO.items():
            img.write(a, branch(a, syms[k], bl), k, branch(a, original, bl))
        img.write(
            0x8086D6A,
            branch(0x8086D6A, syms["glyph_alloc_fb"], True),
            "glyph_alloc_fb",
            branch(0x8086D6A, 0x804B18C, True),
        )
        img.write(
            0x8086DF8,
            branch(0x8086DF8, syms["glyph_decode_free"], True),
            "glyph_decode_free",
            branch(0x8086DF8, 0x804B33C, True),
        )
        img.write(
            0x8094FCA,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp in Multi",
            bytes.fromhex("0dd0"),
        )
        img.write(
            0x808B2D0,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp page render in Multi",
            bytes.fromhex("0ad0"),
        )
        img.write(
            0x808B1A4,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp UI in Multi",
            bytes.fromhex("1fd0"),
        )
        img.write(
            0x801828A,
            bytes.fromhex("002850d0022816d0"),
            "Do not pre-flash when M is OFF on Gr TEST",
            bytes.fromhex("002818bf02284ed0"),
        )
    else:
        img.write(0x809AD00, branch(0x809AD00, syms["clearR"], True), "clearR", bytes.fromhex("08f094f9"))
        img.write(
            0x80A949A,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp entry in Multi",
            bytes.fromhex("0fd0"),
        )
        img.write(
            0x80A6162,
            bytes.fromhex("00bf"),
            "Keep wireless Modeling Lamp active in Multi",
            bytes.fromhex("17d0"),
        )
        img.write(
            0x80180EE,
            bytes.fromhex("002850d0022816d0"),
            "Do not pre-flash when M is OFF on Gr TEST",
            bytes.fromhex("002818bf02284ed0"),
        )
        img.write(
            0x80A6356,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp TX in Multi",
            bytes.fromhex("37d0"),
        )
        img.write(
            0x80A88F8,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp context in Multi",
            bytes.fromhex("0fd0"),
        )
        img.write(
            0x80A8DFE,
            bytes.fromhex("00bf"),
            "Allow wireless Modeling Lamp queue in Multi",
            bytes.fromhex("09d0"),
        )
    # Both original and alias fonts (including the restored RX badge) must follow their readers.
    for k, addr in [
        ("glyph_read", old["glyph_read"] if r else 0x8086A84),
        ("large_glyph", old["large_glyph"]),
    ]:
        for m in re.finditer(re.escape(word(addr | 1)), img.data[:0xA0000]):
            a = img.base + m.start()
            if any(x <= a < y for x, y in img.pool):
                continue
            require(not a % 4 and not any(x <= a < y for x, y in img.pool), (hex(a), k))
            img.write(a, word(syms[k] | 1), k)
    for f in img.fonts:
        img.write(f + 4, word(syms["glyph_read"] | 1), "extended face")
    for a, k, b in [
        (0x80A290C, "ringHeight", bytes.fromhex("10314720")),
        (0x80A295E, "placeRows", bytes.fromhex("2de9f041")),
        (0x80A26B8, "restoreY", branch(0x80A26B8, 0x80A29CE)),
    ]:
        img.write(a, branch(a, syms[k]), k, b)
    for pc, fn, target in (
        [(0x809A934, "storeR", 0x809EE9C)]
        if r
        else [
            (0x809466A, "compare6", 0x809446C),
            (0x8094786, "storeAux", 0x8094832),
            (0x8094792, "storeMain", 0x809FF48),
        ]
    ):
        img.write(pc, branch(pc, syms[fn], True), fn, branch(pc, target, True))
    offset = (0x809BE3F if r else 0x809C1CB) - img.base
    require(img.out[offset : offset + 34] == bytes.fromhex(
        "20fb0e061f800ef8bfddf907df04f5cf10fccffd00f8e0071f00ff071ff8e0ffd7bd"
    ), img.name)
    # The physical MENU stub preserves all input registers and only needs
    # a boolean handled result. Delegate non-Multi pages to the same handler.
    pc, old_menu = (0x8097C6A, 0x80A9444) if r else (0x80AB426, 0x808C964)
    img.write(pc, branch(pc, syms["multi_menu"], True), "Multi MENU",
              branch(pc, old_menu, True))
    tf_site, tf_orig = (0x8018184, 0x8020F84) if r else (0x8018320, 0x8020EF4)
    img.write(
        tf_site,
        branch(tf_site, syms["multi_test_fire"], True),
        "multi_test_fire",
        branch(tf_site, tf_orig, True),
    )
    img.write(
        step,
        branch(step, syms["pulse_step"]),
        "Multi Gr step",
        bytes.fromhex("28b1ff29"),
    )
    img.write(
        drag,
        branch(drag, syms["pulseDrag"]),
        "Multi relative drag",
        bytes.fromhex("1cf80300"),
    )
    loc_drag = 0x802AE68 - 20 * r
    img.write(
        loc_drag,
        branch(loc_drag, syms["localPulseDrag"]),
        "Local Multi relative drag",
        bytes.fromhex("1cf80300"),
    )
    # Original scaling instructions in both parents.json images (20/22/20 bytes).
    scale = "10fb01f0c112a1ebe070c1b201eb810202ebc101"
    local_scale = "cd2011fb00f0c112a1ebe070c1b201eb810202ebc101"
    for address, label, patches in (
        (0x80595EA, "Multi RX power bar", [
            (-16, "4222", "5022"), (0, "c0f14600", "c0f16401"), (4, scale, "00bf" * 10),
            (26, "491c", "00bf"), (38, "0522", "5022"), (50, "0528", "5028"),
        ]),
        (0x8059642, "Local Multi power bar", [
            (-14, "4222", "5022"), (0, "c0f14601", "c0f16401"), (4, local_scale, "00bf" * 11),
            (28, "491c", "00bf"), (40, "0522", "5022"), (54, "0528", "5028"), (58, "0520", "5020"),
        ]),
        (0x8059480, "Local Multi scene-0 power bar", [
            (-16, "4222", "5022"), (0, "c0f14600", "c0f16401"), (4, scale, "00bf" * 10),
            (26, "491c", "00bf"), (38, "0522", "5022"), (50, "1028", "5028"), (54, "1020", "5020"),
        ]),
    ):
        for delta, before, after in patches:
            img.write(address - 124 * r + delta, bytes.fromhex(after), label, bytes.fromhex(before))
    img.write(
        0x809FBDC,
        branch(0x809FBDC, syms["preserve_hidden"]),
        "Preserve hidden groups across sector rollover",
        branch(0x809FBDC, 0x80AA1D0 if r else 0x80A85D8),
    )
    sync = 0x802721C if r else 0x8027230
    require(img.data[sync-img.base+4:sync-img.base+14] == bytes.fromhex("032818bf70472de9f047"), img.name)
    img.write(sync, branch(sync, syms["full_sync"]), "All-Shoot Multi sync guard", bytes.fromhex("5d480078"))
    m_col = 0x80202CC if r else 0x80202AC
    set_col = 0x804FE74 if r else 0x804FEEC
    # Fix 6A: Format Multi RX/on-camera decimal label (+0.x, white) and center denom left so +0.x clears '+'.
    m_frac_bl = 0x80213C6 if r else 0x802133A
    img.write(
        m_frac_bl,
        branch(m_frac_bl, syms["it_multi_dec_tramp"], True),
        "Multi RX/on-camera decimal display",
        branch(m_frac_bl, 0x804AB14 if r else 0x804AB8C, True),
    )
    m_align_x = 0x8021408 if r else 0x802137C
    img.write(
        m_align_x,
        bytes.fromhex("0022"),
        "Center Multi RX/on-camera fraction so +0.x clears '+'",
        bytes.fromhex("1622"),
    )
    # Suppress OEM 0x50 0xB1 0x02 global Multi broadcast when All-Shoot (群拍) is ON.
    mb_site, mb_orig = (0x802729C, 0x8022E80) if r else (0x80272B0, 0x8022DBC)
    img.write(
        mb_site,
        branch(mb_site, syms["multi_bcast_guard"], True),
        "Guard 0x50 0xB1 0x02 Multi broadcast under All-Shoot",
        branch(mb_site, mb_orig, True),
    )
    img.write(
        m_col,
        bytes.fromhex("f0b40c245df804004ff6ff710022")
        + branch(m_col + 14, set_col, True)
        + bytes.fromhex("043cf6d504b000bf00bf"),
        "M power formatter white decimal color",
        bytes.fromhex(
            "22f043fc0146002228462ff0cdfd22f03cfc0146002220462ff0c6fd"
            if r
            else "22f08ffc0146002228462ff019fe22f088fc0146002220462ff012fe"
        ),
    )
    # Disable LVGL state-transition style animations (_lv_obj_style_create_transition)
    # to prevent get_trans_style() from realloc-relocating obj->styles[] into the
    # tail free block and fragmenting the 60 KB heap to OOM during repeated drag/scroll.
    img.write(
        0x8033204 if r else 0x8033244,
        bytes.fromhex("704700bf"),
        "Disable style transition alloc/fragmentation",
        bytes.fromhex("2de9f047"),
    )
    # Linear relative zoom drag (15 px/step, ~half bar full sweep) for Gr zoom page,
    # sharing zoom_rel() with Multi zoom. Pin both original instruction spans
    # (36 and 10 bytes) from the corresponding parents.json image.
    if r:
        img.write(
            0x808B7B6,
            bytes.fromhex("0399") + branch(0x808B7B8, syms["gr_zoom_drag"], True) + bytes.fromhex("00bf") * 15,
            "Gr zoom linear relative drag (continue)",
            bytes.fromhex("039b41f6f322a3f15601982928bf982101ebc1014c315143090d562bb8bf00211df02bf9"),
        )
        img.write(
            0x808BDA0,
            bytes.fromhex("20460399") + branch(0x808BDA4, syms["gr_zoom_drag"], True) + bytes.fromhex("0de0"),
            "Gr zoom linear relative drag (start)",
            bytes.fromhex("039a41f6f321a2f15600"),
        )
    else:
        img.write(
            0x80A6744,
            bytes.fromhex("4146") + branch(0x80A6746, syms["gr_zoom_drag"], True) + bytes.fromhex("00bf") * 15,
            "Gr zoom linear relative drag (continue)",
            bytes.fromhex("a8f15601982928bf982101ebc1014c3141f6f3225143090db8f1560fb8bf002104f07afa"),
        )
        img.write(
            0x80A6D4E,
            bytes.fromhex("20464146") + branch(0x80A6D52, syms["gr_zoom_drag"], True) + bytes.fromhex("0de0"),
            "Gr zoom linear relative drag (start)",
            bytes.fromhex("a8f15600982828bf9820"),
        )
    for address, size in ((reset, reset_size), (arrow, 32)):
        offset = address - img.base
        require(img.out[offset:offset + size] == img.data[offset:offset + size], img.name)
    require(img.out.count(img.data[arrow - img.base:arrow - img.base + 32]) == 1, img.name)
    img.finish(folder, syms)


def v100(m, folder):
    c = cfg[m]
    img = Image("v100/" + c["name"])
    B = img.base
    helpers = menu_offsets(m, img.data)
    meta = img.baseline
    old = meta["symbols"]
    nav = json.loads((H / "zoom_mounts.json").read_text())[m]
    # Keep the native TX role, busy and interrupt checks around the periodic sender.
    ml = dict(C=0x80824A4, F=0x8082494, N=0x80819A0, O=0x8081752, S=0x8082424)[m]
    img.write(ml, bytes.fromhex("00bf"), "TX Multi modeling light", bytes.fromhex("23d0" if m == "O" else "24d0"))
    lock = bytes.fromhex("0278002a1cbf0770f7740cd0")
    require(img.data.count(lock) == 1, img.name)
    loc = img.data.index(lock) - 2
    require(img.data[loc + 1] == 0x48, img.name)
    locked = img.read(B + ((loc + 4) & ~3) + 4 * img.data[loc])
    require(locked == c["ctrl"] + (0x86 if m == "N" else 0x88), img.name)
    # Limit the intact 26 px face to its ASCII prefix so CJK uses the preset fallback.
    preset_face = dict(C=0x808F46C, F=0x808F458, N=0x8080380, O=0x808E714, S=0x808F3E8)[m]
    clean_face = dict(C=0x8091644, F=0x8091630, N=0x807C860, O=0x80908EC, S=0x80915C0)[m]
    for face in (preset_face, clean_face):
        require(img.read(face + 4) == (B + c["glyph"] | 1), img.name)
        require(img.read(face + 8) == 0x5001A, img.name)
    require(img.read(clean_face + 16) == clean_face + 24, img.name)
    native_digits = c["fonts"][1][2] + 0x62370 - 0x4B868
    require(img.data[native_digits : native_digits + 8] == bytes.fromhex(
        "6200a02f2c3c02fb"
    ), img.name)
    fraction = c["fonts"][1][2] + 0x5A064 - 0x4B868
    require(img.data[fraction + 44 : fraction + 48] == bytes.fromhex("0f1e00fe"), img.name)
    [(left, right)] = [
        (a, b) for a, b, k in meta["edits"] if k == "Multi panel and transport"
    ]
    # Reserve a private descriptor and sparse cmap in the reclaimed panel region.
    require(left % 4 == 0 and img.read(clean_face + 32) == clean_face + 48, img.name)
    copy = bytearray(img.data[clean_face + 24 - B : clean_face + 68 - B])
    start, _, gid, table, offsets, count, kind = struct.unpack_from("<IHHIIHB", copy, 24)
    require((start, gid, offsets, count, kind) == (0x25, 1, 0, 74, 3), img.name)
    codes = struct.unpack_from("<74H", img.data, table - B)
    require(max(codes[:55]) < 0x7F - start <= min(codes[55:]), img.name)
    struct.pack_into("<I", copy, 8, B + left + 24)
    struct.pack_into("<H", copy, 28, 0x7F - start)
    struct.pack_into("<H", copy, 40, 55)
    img.write(B + left, copy, "Preset ASCII descriptor and cmap")
    img.write(preset_face + 16, word(B + left), "Native 26px preset glyphs",
              word(0x80B8A4C if m == "N" else preset_face + 24))
    img.space(B + left + len(copy), B + right)
    font, _, _, n = c["fonts"][1]
    img.compress(font + B, n, B + c["glyph"])
    med, _, _, med_n = c["fonts"][2]
    img.compress(med + B, med_n, B + c["glyph"])
    extra = 0x8061364 + c["fonts"][1][2] - 0x4B868
    img.compress(extra, 32, B + c["glyph"])
    const = {
        k.upper(): c[k]
        for k in (
            "role",
            "ctrl",
            "group",
            "screen",
            "power",
            "count",
            "hz",
            "shift",
            "mask",
            "sel",
            "language",
        )
    }
    # Same TEST tail as the native Gr picker. Verify the load before binding it.
    site = TEST[m] + 10
    require(img.data[site + 1 : site + 8] == bytes.fromhex("480078002818bf"), img.name)
    local_test = img.read(B + ((site + 4) & ~3) + 4 * img.data[site])
    require((
        local_test
        == LOCAL[m]
    ), img.name)
    const.update(
        LOCKED=locked,
        LOCAL_TEST=local_test,
        SLOT=dict(C=0x20000553, N=0x20000513, S=0x20000555, F=0x20000503, O=0x2000054D)[
            m
        ],
        SETTINGS=dict(C=0x2000133C, N=0x20001300, S=0x20001340, F=0x200012F0, O=0x2000133C)[
            m
        ],
        STROBE_KEEP=KEEP[m],
        HEAD=c["ctrl"] + 7,
        LIMIT=B + c["limit"],
        FRACTION=B + c["fonts"][1][2] + 0x5A064 - 0x4B868,
        FRBITS=B + c["fonts"][1][2] + 0x594A8 - 0x4B868,
        BIG=B + c["fonts"][1][2] + 0x62358 - 0x4B868,
        BIGBITS=B + c["fonts"][1][2] + 0x5DF40 - 0x4B868,
        SMALL=B + c["fonts"][1][1],
        SMBITS=B + c["fonts"][1][2],
        MED=B + c["fonts"][2][1],
        MEBITS=B + c["fonts"][2][2],
        LARGE=B + c["fonts"][1][2] + 0x5C974 - 0x4B868,
        LGBITS=B + c["fonts"][1][2] + 0x5B150 - 0x4B868,
        GR_LIST=nav.get("gr_list", 0x200015C4),
        GR_PAINT=nav.get("gr_paint", 0x807EA75),
    )
    # The +0.3 path on four mounts still branches into the second half
    # of the Gr cap call. Match N and join before the shared clamp/write.
    prefix = bytes.fromhex("032101eb4201")
    suffix = bytes.fromhex("7be77be7" if m == "N" else "19547be7")
    require(img.data.count(prefix + suffix) == 1, img.name)
    gr = img.data.index(prefix + suffix)
    require(img.data[gr - 252 : gr - 248] == bytes.fromhex("c0f16500"), img.name)
    if m != "N":
        img.write(
            B + gr + 6, bytes.fromhex("7be7"), "Gr thirds shared clamp", suffix[:2]
        )
    for delta, target, op in [
        (556, "gr_thirds", "c9b2b2b3"),
        (534, "gr_tenths", "42b1642a"),
    ]:
        require(img.data[gr - delta : gr - delta + 4] == bytes.fromhex(op), img.name)
    calls = dict(
        grid_thirds=gr - 322,
        grid_tenths=gr - 488,
        navigate=c["nav"],
        native_full_sync=c["sync"] + 10,
        event_send=0x2D718 + dict(S=0x920, C=0x7D0, N=0, F=0x8B0, O=-0x24C)[m],
        scroll_by=SCROLL_BY[m] - 0x8000,
        move_children_by=dict(C=0x3CDD0, N=0x3C5FC, S=0x3CF1C, F=0x3CEAC, O=0x3C3B0)[m]
        - 0x8000,
        child=c["child"],
        legacy_init=c["init"],
        tx_tail=c["send"] + 4,
        old_read=c["read"],
        legacy_poll=c["service"],
        legacy_gate=c["oldfire"],
        delay=c["delay"],
        get_mask=c["api"],
        set_mask=c["api"] + 4,
        bitmap=c["glyph"],
        now=c["tick"] - 20,
        invalid=INVALID[m],
        multi_fire_orig=dict(C=0x80125E8, F=0x80133AC, N=0x8012534, O=0x80124A8, S=0x8013124)[m] - B,
        strobe_start_orig=STROBE[m] - B,
        zoom_hook2=dict(C=0x8084564, F=0x8084550, N=0x8082A40, O=0x808380C, S=0x80844E0)[m] - B,
        lv_event_orig=dict(C=0x80BFFA6, F=0x8084AB8, N=0x809E1FE, O=0x80BFFEC, S=0x80BCBD4)[m] - B,
        lv_label_set_text_fmt_native=dict(C=0x80394BA, F=0x8039596, N=0x8038CE6, O=0x8038A9A, S=0x8039606)[m] - B,
        lv_label_set_text_native=dict(C=0x8039444, F=0x8039520, N=0x8038C70, O=0x8038A24, S=0x8039590)[m] - B,
        lv_obj_set_style_text_color_native=dict(C=0x803E768, F=0x803E844, N=0x803DF94, O=0x803DD48, S=0x803E8B4)[m] - B,
    )
    defs = {k: B + a + 1 for k, a in calls.items()}
    # Only wrap the recursive child paint call in LVGL's redraw loop.
    draw_loop = bytes.fromhex("b068006850f824102846")
    require(img.data.count(draw_loop) == 1, img.name)
    paint = B + img.data.index(draw_loop) + len(draw_loop)
    require(img.data[paint-B+4:paint-B+10] == bytes.fromhex("641ca045f5d8"), img.name)
    native = dict(S=0x8047214, C=0x804703C, F=0x8047174, O=0x8046648, N=0x804689C)[m]
    defs["native_child_draw"] = native | 1
    # Use the exact same lv_group_focus_obj as the OEM Gr zoom entry.
    focus = dict(S=0x8036B60, C=0x8036A10, F=0x8036AF0, O=0x8035FF4, N=0x8036240)[m]
    call = (nav["switch"] & ~1) + 56
    require(img.data[call-B:call-B+4] == branch(call, focus, True), img.name)
    defs["focus_row"] = focus | 1
    # Settings top-left '<' back button lacked its 1-glyph arrow font, rendering a missing-glyph box.
    btn_pat = bytes.fromhex("2c210191262100910121")
    require(img.data.count(btn_pat) == 1, img.name)
    back_bl = B + img.data.index(btn_pat) + 0x1e
    require(img.data[back_bl - 2 - B : back_bl - B] == bytes.fromhex("2846"), img.name)
    def _bl_dst(pc):
        h1, h2 = struct.unpack_from("<HH", img.data, pc - B)
        S, i10, j1, j2, i11 = (h1 >> 10) & 1, h1 & 0x3ff, (h2 >> 13) & 1, (h2 >> 11) & 1, h2 & 0x7ff
        imm = (S << 24) | ((1 ^ j1 ^ S) << 23) | ((1 ^ j2 ^ S) << 22) | (i10 << 12) | (i11 << 1)
        return pc + 4 + (imm - (1 << 25) if S else imm)
    center_fn = _bl_dst(back_bl)
    stf_idx = img.data.rfind(bytes.fromhex("00220646"), 0, back_bl - B)
    require(stf_idx > 0 and _bl_dst(B + stf_idx + 10) == center_fn, img.name)
    stf_fn = _bl_dst(B + stf_idx + 4)
    cmap_pat = bytes.fromhex("3c00000001000100000000000000000000000200")
    require(img.data.count(cmap_pat) == 1, img.name)
    back_font = B + img.data.index(cmap_pat) - 0x30
    require(img.read(back_font) == img.read(B + font), img.name)
    const["BACK_FONT"] = back_font
    const["GR_FONT"] = dict(C=0x80BB9B8, F=0x80BB9A4, N=0x80BE31C, O=0x80BAC60, S=0x80BB934)[m]
    # Locate the protocol selector row's lv_obj_set_size call and clear LV_OBJ_FLAG_SCROLLABLE (0x10).
    proto_pat = bytes.fromhex("4ff4e6714e220746")
    require(img.data.count(proto_pat) == 1, img.name)
    proto_bl = B + img.data.index(proto_pat) + 8
    proto_set_size = _bl_dst(proto_bl)
    cf_pat = bytes.fromhex("70b584b00c460546")
    cf_hits = []
    pos = 0
    while True:
        j = img.data.find(cf_pat, pos)
        if j < 0:
            break
        if b"\x14\xf0\x10\x0f" in img.data[j : j + 24]:
            cf_hits.append(B + j)
        pos = j + 2
    require(len(cf_hits) == 1, img.name)
    proto_clear_flag = cf_hits[0]
    defs.update(
        switch_zoom=nav["switch"],
        gr_get=0x80BCE49,
        gr_set=0x80BCDDF,
        set_text_font=stf_fn | 1,
        center_obj=center_fn | 1,
        native_set_size=proto_set_size | 1,
        native_clear_flag=proto_clear_flag | 1,
    )
    refresh = ml - (0x1a if m == "O" else 0x18)
    require(img.data[refresh - B - 8:refresh - B] == bytes.fromhex("f8b5eff3108572b6"), img.name)
    refresh_fn = dict(C=0x8081b10, F=0x8081afc, N=0x8081008, O=0x8080db8, S=0x8081a8c)[m]
    defs["lamp_refresh"] = refresh_fn | 1
    def unique(pattern):
        require(img.data.count(pattern) == 1, (m, pattern.hex()))
        return B + img.data.index(pattern)

    # Match lv_anim_get and scroll_by's Y animation fields and callback literal.
    get = unique(bytes.fromhex("70b505460c460a48"))
    require(img.data[get-B+12:get-B+30] == bytes.fromhex("68b10168a94204d14168a14214bf002c70bd"), img.name)
    defs["native_anim_get"] = get | 1
    scroll = calls["scroll_by"]
    require(img.data[scroll+0xfe:scroll+0x108] == bytes.fromhex("0891cde9091007480190"), img.name)
    const["SCROLL_Y_CB"] = img.read(B + scroll + 0x124)
    require(const["SCROLL_Y_CB"] == unique(bytes.fromhex("826812b1528a524212b211440ab20021")) | 1, img.name)
    # LVGL driver->draw_buf (+12), flushing and flushing_last (+16/+20).
    require(unique(bytes.fromhex("c26800211161c06841617047")) == B + c["ready"], img.name)
    unique(bytes.fromhex("4ff00108c4f8108078680068c068816911f0010f19bf806910f0020f0020606118bfc4f81480"))
    # Hook the refresh timer's first tick read before native layout starts.
    refresh_tick = unique(bytes.fromhex("4ff0000adff880818346cdf800a0")) - 4
    require(img.data[refresh_tick-B-8:refresh_tick-B] == bytes.fromhex("2de9f04f83b00446"), img.name)
    require(_bl_dst(refresh_tick) == (defs["now"] & ~1), img.name)
    # NVIC IRQ 88 follows the 16 core vectors. Check the original handler,
    # driver's two flags and the native CFBAR/VBlank request on each mount.
    irq = img.read(B + (16 + 88) * 4) - 1
    require(img.data[irq-B+8:irq-B+28] == bytes.fromhex("002808bf10bd0120064908700649087006480068"), img.name)
    require(img.data[irq-B+28:irq-B+32] == branch(irq+28, B+c["ready"], True), img.name)
    flags = img.read(irq+48)
    require(img.read(irq+44) == flags+1 and img.read(irq+52) == flags+4, img.name)
    require(img.read(B+c["driver"]+92) == flags, img.name)
    flush = img.read(B+c["driver"]+84) - 1
    require(img.data[flush-B:flush-B+16] == bytes.fromhex("04488178002101704170034802600846"), img.name)
    require(img.read(flush+20) == flags and img.read(flush+24) == 0x400168ac, img.name)
    reload_fn = _bl_dst(flush+16)
    require(img.read(reload_fn+20) == 0x40016824 and img.read(reload_fn+8) == 0x0002f040, img.name)
    const["LCD_FLAGS"] = flags
    defs["native_ready"] = B+c["ready"]+1
    # lv_disp_get_default and the active root at disp + 16 in the refresh path.
    require(img.data[c["ready"]+14:c["ready"]+20] == bytes.fromhex("0148c0687047"), img.name)
    unique(bytes.fromhex("002e04bf7868066931462046"))
    defs["native_display"] = (B + c["ready"] + 14) | 1
    overlay = _bl_dst(unique(bytes.fromhex("d5f88400b8b9")) + 6)
    require(img.read(overlay + 0xe0) == c["screen"], img.name)
    require(img.read(overlay + 14) == 0x1084f8d4, img.name)  # SCREEN + 0x84
    # Intercept only the tail of the 250 ms timer, after its housekeeping.
    snap = unique(bytes.fromhex("10b5104c00206070"))
    require(img.read(snap + 0x4c) == snap | 1 and img.read(snap + 0x54) == nav["gr_list"], img.name)
    require(img.data[snap-B+0x34:snap-B+0x40] == bytes.fromhex("b4f9221001220068bde81040"), img.name)
    restore = 0x80bd452
    require(img.data[restore-B-6:restore-B] == bytes.fromhex("204641460022"), img.name)
    scroll_y = _bl_dst(restore)
    require(img.data[scroll_y-B:scroll_y-B+10] == bytes.fromhex("70b50e46154604460849"), img.name)
    require(img.read(scroll_y + 0x2c) == const["SCROLL_Y_CB"], img.name)
    defs.update(native_scroll_y=scroll_y | 1, native_anim_del=_bl_dst(scroll_y + 10) | 1)
    # Native VPM2 journal. Offsets below are relative to the shared TX gate.
    gate = unique(bytes.fromhex("0648007803281cbf002070470448007800f00300023818bf01207047")
                  + word(c["role"]) + word(c["ctrl"]) + bytes.fromhex("014601200022ffe7"))
    base = gate - 0xe9d8
    render = unique(bytes.fromhex("2de9f04f8db08346")) + 0x14
    clear = unique(bytes.fromhex("0720022908bf0620")) + 8
    clear_fn = _bl_dst(clear)
    require(img.data[clear_fn - B + 4:clear_fn - B + 10] == bytes.fromhex("894c61790029"), img.name)
    clear_model = clear + 0x30
    require(img.data[clear_model - B - 4:clear_model - B] == bytes.fromhex("2846ff21"), img.name)
    defs.update(preset_clear_model=_bl_dst(clear_model) | 1, preset_query=base + 0xe695, preset_native=base + 0xe6b3,
                preset_commit=base + 0xe9fd, preset_latest=base + 0xe745,
                preset_gr_store=base + 0xea6f, preset_finish=base + 0xeb59)
    # Both Gr pages use 20 children. Bind their distinct callbacks at source.
    picker = unique(bytes.fromhex("2de9f04f85b0054600204c210026"))
    pick_refresh = unique(bytes.fromhex("2de9f843c66a0446022e03d12046"))
    destroy = unique(bytes.fromhex("10b5c468002060630220e0622046"))
    engine = unique(bytes.fromhex("2de9f04f9db070b31f46"))
    callback = dict(C=0x805A650, F=0x805A63C, N=0x80BC404, O=0x80598F8, S=0x805A5CC)[m]
    require(img.data[callback-B:callback-B+4].hex() == ("2de9ff47" if m == "N" else "f8b50546"), img.name)
    pick_calls = [(picker + 40, "pick_mask"), (pick_refresh + 24, "pick_apply"),
                  (pick_refresh + 14, "pick_restore"), (destroy + 14, "pick_restore")]
    for pc, name in pick_calls:
        target = _bl_dst(pc)
        require(img.data[pc-B:pc-B+4] == branch(pc, target, True), img.name)
        resolved = defs.setdefault("gr_" + name, target | 1)
        require(resolved == target | 1, (img.name, name, hex(pc)))
    require((defs["gr_pick_apply"] & ~1) == unique(bytes.fromhex("b0b50d4689b20446")), img.name)
    require((defs["gr_pick_restore"] & ~1) == unique(bytes.fromhex("70b5b0b10446807ea8b1")), img.name)
    menu_key = B + dict(C=0x9DA0, F=0xAB84, N=0x9D2C, O=0x9C80, S=0xA914)[m]
    require(img.read(menu_key + 4 + 0x25 * 4) == c["screen"] + 7, img.name)
    nav_push = B + c["nav"] + 6
    require(img.data[nav_push-B-6:nav_push-B] == bytes.fromhex("0c2828bf7047"), img.name)
    defs.update(nav_tail=nav_push + 5, gr_link_event=callback | 1, gr_link_tail=engine + 5,
                screen_number=c["screen"] + 7, gr_menu_tail=menu_key + 5)
    with tempfile.TemporaryDirectory() as td:
        t = Path(td)
        (t / "cfg.h").write_text(
            "".join(f"#define {k} {hex(v)}u\n" for k, v in const.items())
        )
        sources = [V / "hooks.S", H / "panel.c", H / "vslide.S"]
        options = ["-I" + str(V)]
        if m in "CF":
            start, pattern = {
                "C": (0x7B66, "b07a5a2888bf5a2004d8a073142838bf142000d2a073"),
                "F": (0x86C2, "b87a5a2888bf5a2004d8e873142838bf142000d2e873"),
            }[m]
            original = bytes.fromhex(pattern)
            require(img.data[start : start + len(original)] == original, img.name)
            defs.update(
                lamp_power=c["power"],
                clamp_body=B + start + 5,
                store_body=B + start + 21,
            )
            sources.append(H / "body.S")
            options.append("-DBODY_" + m)
        syms = link(img, t, sources, defs, "display", options)
        for pc, name in pick_calls:
            img.write(pc, branch(pc, syms[name], True), "Multi " + name,
                      branch(pc, defs["gr_" + name] & ~1, True))
        img.write(nav_push, branch(nav_push, syms["selection_nav"]), "Release selection before navigation",
                  bytes.fromhex("2de9f84f"))
        img.write(menu_key, branch(menu_key, syms["menu_key"]), "Multi selection MENU",
                  bytes.fromhex("10b5254c"))
        img.write(engine, branch(engine, syms["link_operation"]), "Multi link operation",
                  bytes.fromhex("2de9f04f"))
        pointers = [B + match.start() for match in re.finditer(re.escape(word(callback | 1)), img.data)]
        require(len(pointers) == (3 if m == "N" else 2), img.name)
        for pc in pointers:
            img.write(pc, word(syms["link_event"] | 1), "Native link events", word(callback | 1))
        sync = c["sync"]
        require(img.data[sync+4:sync+12] == bytes.fromhex("032818bf704770b5"), img.name)
        require(img.read(B + sync + 4 + 4 * img.data[sync]) == c["role"], img.name)
        img.write(B + sync, branch(B + sync, syms["full_sync"]), "All-Shoot Multi sync guard",
                  bytes([img.data[sync]]) + bytes.fromhex("480078"))
        img.write(snap + 0x40, branch(snap + 0x40, syms["snap_y"]), "Gr snap timer",
                  branch(snap + 0x40, scroll_y))
        img.write(restore, branch(restore, syms["restore_y"], True), "LCSR ring restore",
                  branch(restore, scroll_y, True))
        for site, old_fn, target in [
            (refresh, refresh_fn, "lamp_check"),
            (base + 0xee44, gate, "preset_tx"),
            (base + 0xee5a, base + 0xe6b2, "preset_action"),
            (render, base + 0xe694, "preset_render"),
            (clear, clear_fn, "preset_action"),
            (clear_model, _bl_dst(clear_model), "preset_clear_group"),
        ]:
            img.write(site, branch(site, syms[target], True), target, branch(site, old_fn, True))
        # Grow the stack-local extension from 156 to 244 bytes. Leave the last
        # erased word, main page, global settings and commit marker in place.
        for off, before, after in [
            (0xea08, "abb0", "c1b0"), (0xea1e, "2bb0", "41b0"),
            (0xea0e, "2aa8", "40a8"), (0xea10, "29a9", "3fa9"),
            (0xea24, "dde92945", "dde93f45"), (0xeb84, "2a9d", "409d"),
            (0xec6c, "2a98", "4098"), (0xea30, "9c28", "f428"),
            (0xea4c, "9c22", "f422"), (0xeb96, "9c22", "f422"),
            (0xeca6, "9c2e", "f42e"),
            (0xeb6c, "012a", "002a"),  # Power-only Multi also needs the extension.
        ]:
            img.write(base + off, bytes.fromhex(after), "VPM2 extension", bytes.fromhex(before))
        for off, before, target in [(0xe7b4, "40469047", "preset_validate"),
                                    (0xed08, "9c21c047", "preset_checksum"),
                                    (0xea6a, "b54a1078", "preset_store")]:
            img.write(base + off, branch(base + off, syms[target], True), target, bytes.fromhex(before))
        if m in "CF":
            img.write(
                B + start,
                branch(B + start, syms["body_multi"]),
                "Retain local Multi power on invalid shoe value",
                original[:4],
            )
    for delta, target in [(556, "gr_thirds"), (534, "gr_tenths")]:
        img.write(
            B + gr - delta, branch(B + gr - delta, syms[target]), "Gr relative travel"
        )
    img.write(refresh_tick, branch(refresh_tick, syms["refresh_tick"], True),
              "Sync Multi before layout", branch(refresh_tick, defs["now"] & ~1, True))
    img.write(irq, branch(irq, syms["ltdc_irq"]), "LTDC ready on reload completion",
              bytes.fromhex("10b50120"))
    img.write(paint, branch(paint, syms["multi_child_draw"], True),
              "Multi list paint clip", branch(paint, native, True))
    img.write(back_bl, branch(back_bl, syms["settings_back_lbl"], True),
              "Settings back arrow font", branch(back_bl, center_fn, True))
    img.write(proto_bl, branch(proto_bl, syms["proto_row_size"], True),
              "Protocol row non-scrollable", branch(proto_bl, proto_set_size, True))
    # Select the Gr content tree at construction, before the first refresh.
    # The later mode check still initializes native Multi count/rate state.
    anchor = bytes.fromhex("9c21daf8a401")
    require(img.data.count(anchor) == 1, img.name)
    site = img.data.index(anchor) - 84
    require(img.data[site - 6 : site] == bytes.fromhex("02294ff00101"), img.name)
    img.write(B + site, b"\x00\xbf", "Multi uses Gr list", b"\x39\xd0")
    # Unify Modeling Lamp fast-select group button font (M/A vs B..9): the 33px overlay font
    # holds undersized M/A glyphs while B..9 fall through to the 29px font (0x80be31c / 0x80be2d8).
    # Copy the 29px fallback lv_font_t directly into the 33px header so every letter uses one font
    # without altering Power's separate 0x80bb91c arrow font.
    # V100N lacks a dedicated 13-glyph overlay font (0x8084DB0 is its 33px main UI font), so skip N.
    ml_font33 = dict(C=0x80BB9B8, F=0x80BB9A4, O=0x80BAC60, S=0x80BB934).get(m)
    if ml_font33:
        ml_fb = struct.unpack_from("<I", img.data, ml_font33 - B + 20)[0]
        ml_dsc = struct.unpack_from("<I", img.data, ml_font33 - B + 16)[0]
        ml_cmaps = struct.unpack_from("<I", img.data, ml_dsc - B + 8)[0]
        ml_rlen = struct.unpack_from("<H", img.data, ml_cmaps - B + 4)[0]
        require(ml_rlen <= 16, (m, hex(ml_font33), ml_rlen))
        require(struct.unpack_from("<HH", img.data, ml_font33 - B + 8) == (33, 7), img.name)
        require(struct.unpack_from("<HH", img.data, ml_fb - B + 8) == (29, 3), img.name)
        img.write(
            ml_font33,
            img.data[ml_fb - B : ml_fb - B + 24],
            "Uniform Modeling Lamp group font (29px fallback)",
            img.data[ml_font33 - B : ml_font33 - B + 24],
        )
    # Enable Preset(6), Modeling(8), and Select(10) in Multi menu while enabling native Link(11). Shoot(5) stays disabled.
    menu_pat = bytes.fromhex("b8f1010f05d199f8000000f003000228")
    require(img.data.count(menu_pat) == 1, img.name)
    msite = B + img.data.index(menu_pat) + 6
    img.write(
        msite,
        bytes.fromhex("2846") + branch(msite + 2, syms["menu_tile_ok"], True) + bytes.fromhex("002800bf"),
        "Multi menu enables Preset/Modeling/Select/Link",
        menu_pat[6:],
    )
    for offset in helpers[1:]:
        img.write(B + offset, bytes.fromhex("0120704700bf00bf"),
                  "Allow Preset/Modeling/Select in Multi", MENU_HELPER)
    img.write(
        med + B + 4, word(syms["decode"] | 1), "MED font decoder", word(B + c["glyph"] + 1)
    )
    img.write(
        extra + 4, word(syms["decode"] | 1), "Gr font decoder", word(B + c["glyph"] + 1)
    )
    fix_local(img, c, syms)
    for name, fn in [
        ("input", "read_input"),
        ("flush", "flush_entry"),
        ("heap", "reset_heap"),
        ("send", "filter_old"),
        ("gate", "gate"),
        ("poll", "service"),
        ("full", "service"),
    ]:
        a = c[name] + B
        bl = name != "send"
        img.write(a, branch(a, syms[fn], bl), fn, branch(a, old[fn], bl))
    for a, k, orig in [
        (0x80BCDA0, "zoom_write", 0x80BCDDE),
        (0x80BCDA4, "zoom_read", 0x80BCE48),
    ]:
        img.write(a, branch(a, syms[k]), k, branch(a, orig))
    # Do not trigger TTL pre-flash when local M is OFF (mode 2) on Gr TEST fire.
    gr_tf = dict(
        C=(0x800E53A, "002818bf022802d0", "002804d0022807d0"),
        F=(0x800F00A, "002818bf0228e8d1", "0228ecd00028e8d1"),
        N=(0x800E39C, "002818bf0228e4d1", "0228e8d00028e4d1"),
        O=(0x800E59E, "002818bf0228e4d1", "0228e8d00028e4d1"),
        S=(0x800EEB0, "002818bf0228e4d1", "0228e8d00028e4d1"),
    )[m]
    img.write(
        gr_tf[0],
        bytes.fromhex(gr_tf[2]),
        "Do not pre-flash when M is OFF on Gr TEST",
        bytes.fromhex(gr_tf[1]),
    )
    # Guard V100 Multi local fire against U(POWER)==255 (M=OFF) out-of-bounds pulse table read.
    mf_site = dict(C=0x800E54E, F=0x800F018, N=0x800E3AA, O=0x800E5AC, S=0x800EEBE)[m]
    mf_orig = dict(C=0x80125E8, F=0x80133AC, N=0x8012534, O=0x80124A8, S=0x8013124)[m]
    img.write(
        mf_site,
        branch(mf_site, syms["multi_fire_guard"], True),
        "Guard V100 Multi local fire when M is OFF",
        branch(mf_site, mf_orig, True),
    )
    # Fix 2: Allow drawer taps while Zoom page is open and exit Zoom cleanly on Gr<->Multi toggle.
    bw_hook2 = dict(C=0x805F87C, F=0x80835DC, N=0x8083B9A, O=0x80BC938, S=0x80834CC)[m]
    img.write(
        bw_hook2,
        branch(bw_hook2, syms["zoom_event_gate"]),
        "Zoom page drawer event gate",
        branch(bw_hook2, B + calls["zoom_hook2"]),
    )
    # Fix 5: Click-to-strobe TEST in Multi (set STROBE_KEEP=1) and stop local M without broadcasting 0x21 abort.
    bleq_test = B + TEST[m] + 34
    require(img.data[bleq_test - 2 - B : bleq_test - B] == bytes.fromhex("08bf"), img.name)
    img.write(
        bleq_test,
        branch(bleq_test, syms["multi_test_strobe"], True),
        "Multi TEST click-to-strobe",
        branch(bleq_test, B + calls["strobe_start_orig"], True),
    )
    stop_cmp3 = dict(C=0x801249C, F=0x801323E, N=0x80123E8, O=0x801233A, S=0x8012FD4)[m]
    img.write(
        stop_cmp3,
        bytes.fromhex("10bd00bf00bf"),
        "Do not broadcast 0x21 strobe abort on local stop",
        bytes.fromhex("032818bf10bd"),
    )
    # Fix 6B: Format native Multi decimal label (+0.x, white) on RX and on-camera screens.
    frac_bl = dict(C=0x8012BC4, F=0x80139A8, N=0x8012AB0, O=0x8012A44, S=0x8013720)[m]
    img.write(
        frac_bl,
        branch(frac_bl, syms["v100_multi_dec_tramp"], True),
        "Native Multi RX/body decimal display",
        branch(frac_bl, B + calls["lv_label_set_text_native"], True),
    )
    img.write(
        B + c["fonts"][0][0] + 4,
        word(syms["decode"] | 1),
        "32px font decoder",
        word(old["decode"] | 1),
    )
    img.write(
        B + font + 4,
        word(syms["decode"] | 1),
        "small font decoder",
        word(B + c["glyph"] + 1),
    )
    img.finish(folder, syms)


if __name__ == "__main__":
    if subprocess.check_output([zig, "version"]).strip() != b"0.16.0":
        raise RuntimeError("Zig 0.16.0 required")
    for model in sys.argv[1:] or ["0", "1", *cfg]:
        if model in ("0", "1"):
            it(int(model), H / "output")
        else:
            v100(model, H / "output")
