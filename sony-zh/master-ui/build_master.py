"""Rebuild the master UI from the byte-verified native-OFF release."""

import hashlib, json, os, re, struct, subprocess, sys, tempfile
from pathlib import Path

H = Path(__file__).resolve().parent
SRC = H.parent
V = SRC.parent / "V100/source/multi-layout02"
sys.path.insert(0, str(SRC))
from elf import branch, contents
from linkbuild import RMAP, decode
from packfont import optimal
from local import fix_local
from words import labels, encoded_entries

parents = json.loads((H / "parents.json").read_text())
cfg = json.loads((V / "mounts.json").read_text())
sha = lambda b: hashlib.sha256(b).hexdigest()
word = lambda a: struct.pack("<I", a)
import shutil, importlib.util

zig = os.environ.get("IT32_ZIG") or shutil.which("zig")
if not zig:
    zig = str(Path(importlib.util.find_spec("ziglang").origin).parent / "zig")


class Image:
    def __init__(self, name):
        self.name = name
        self.data = (SRC / "build" / name).read_bytes()
        assert sha(self.data) == parents[name]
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
        assert 0 <= i < j <= self.limit
        if old is not None:
            assert self.data[i:j] == old, (
                hex(a),
                info,
                self.data[i:j].hex(),
                old.hex(),
            )
        assert all(j <= l or i >= h for l, h, _ in self.edits), (hex(a), info)
        self.edits.append((i, j, info))
        self.out[i:j] = b

    def space(self, a, b):
        a = (a + 3) & ~3
        assert a < b and all(b <= l or a >= h for l, h in self.pool)
        self.pool.append((a, b))

    def compress(self, f, n, glyph):
        desc = self.read(f + 16)
        p, g = self.read(desc), self.read(desc + 4)
        stride = 16 if self.it else 8
        assert (
            self.read(f + 4) == glyph | 1
            and self.data.count(word(p)) == self.data.count(word(desc)) == 1
        )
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
            assert off & 0xFFFFF == end and size <= (768 if self.it else 404)
            if not size:
                continue
            raw = self.data[p - self.base + end : p - self.base + end + size]
            z = optimal(raw)
            assert decode(z) == raw
            struct.pack_into("<I", idx, k, off - end + len(packed))
            packed += z
            end += size
        assert p + end <= g and len(packed) < end
        self.write(g, idx, "glyph offsets")
        self.write(p, packed, "glyph data")
        self.space(p + len(packed), p + end)
        self.fonts.append(f)

    def finish(self, folder, syms):
        if self.it:
            self.out[0xE1000:0xE1010] = hashlib.md5(self.out[:0xE1000]).digest()
            assert (
                self.out[0xA0000:0xE1000] == self.data[0xA0000:0xE1000]
                and self.out[0xE1010:] == self.data[0xE1010:]
            )
        else:
            assert self.out[0xB8000:] == self.data[0xB8000:]
        assert len(self.out) == len(self.data)
        path = folder / self.name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(self.out)
        meta = dict(
            parent=sha(self.data),
            output=sha(self.out),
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

    objs = []
    for f in files:
        obj = Path(f).stem + ".o"
        run("-c", f, "-o", obj)
        objs.append(obj)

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
    # Size V100 sections within Thumb branch range of native Flash. A
    # zero-based sizing link adds veneers absent from the final image.
    origin = "" if img.it else ". = 0x08008000;\n"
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
        assert not remaining, remaining
    else:
        alloc = {a: [] for a, h in img.pool}
        for n, k in parts:
            fits = [
                (h - a - sum(v if packed(key) else (v + 3) & ~3 for v, key in alloc[a]), a)
                for a, h in img.pool
            ]
            assert max(fits)[0] >= n, (n, k, sum(v for v, a in fits), sorted(fits)[-4:])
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
    free = sum(h - a - len(chunks.get(a, b"")) for a, h in img.pool)
    print(f"{Path(img.name).stem.split('_')[0]} master UI free Flash {free} bytes")
    for a, h in img.pool:
        blob = chunks.pop(a, b"")
        assert len(blob) <= h - a
        img.write(a, blob.ljust(h - a, b"\xff"), "master UI")
    assert not chunks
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
        if k not in ("AUTO", "Auto", "Multi", "MULTI", "ALL", "Step")
    }
    mapping["Pick"] = "\ue100\ue101"
    # Keep only glyphs reachable from the current translation table and ZoomAuto.
    needed = set("".join(mapping.values()) + "AUTO")
    glyphs = [g for c, g in zip(chars, glyphs) if c in needed]
    chars = "".join(c for c in chars if c in needed)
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
        assert left < 16 and w-bottom < 16
        metrics.extend([w, right-left, bottom-top, left | ((w-bottom)<<4)])
    parts.append(b"ZoomAuto\0" + bytes(36 + chars.index(c) for c in "AUTO") + b"\0")

    def block(name, data):
        return f"static const uint8_t {name}[]={{" + ",".join(map(str, data)) + "};\n"

    code = (
        f"#define FIRST 36\n#define TOTAL {len(chars)}\n#define GROUP_END {sum(map(len, parts[:2]))}\n"
        + block("metrics", metrics)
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
RADIO = {
    0x8027252: "multi_gr_sync",
    0x80274AA: "multi_gr_periodic",
    0x80272D0: "multi_sync",
    0x802761A: "multi_periodic",
    0x80275FA: "multi_rearm",
    0x804FB6C: "drawer_state",
    0x808D518: "queue6",
    0x80A08F6: "shoot6",
    0x8094000: "fields6",
    0x8094004: "save6",
    0x8094008: "apply6",
    0x8094010: "clear6",
    0x809498C: "aux6",
    0x8090BCC: "action6",
    0x8090972: "savemask6",
    0x809085A: "toggle6",
}
RMAP.update(
    {
        0x20000B18: 0x20000B1A,
        0x20000B1A: 0x20000B1C,
        0x8059290: 0x8059214,
        0x807ECC8: 0x807E928,
        0x807BEE4: 0x807BB44,
        0x8048540: 0x80484C8,
        0x804E5A4: 0x804E52C,
        0x804E4B4: 0x804E43C,
        0x804CBE6: 0x804CB6E,
        0x804B792: 0x804B71A,
        0x804C0BE: 0x804C046,
        0x804842C: 0x80483B4,
        0x804854C: 0x80484D4,
        0x804D15C: 0x804D0E4,
        0x804FEB0: 0x804FE38,
        0x805005C: 0x804FFE4,
        0x804F844: 0x804F7CC,
        0x20001854: 0x20001898,
        0x200018A8: 0x200018EC,
        0x200019E8: 0x20001A2C,
        0x200019EC: 0x20001A30,
        0x20001058: 0x20001054,
        0x20000AFA: 0x20000AFC,
        0x20000B26: 0x20000B28,
    }
)


def it(r, folder):
    meta = json.loads((SRC / "build/it/manifest.json").read_text())
    path = ["iT32/iT32_V1.18.bin", "iT32R/iT32R_V1.02.bin"][r]
    img = Image("it/" + path)
    step = 0x802E9F0 - 32 * r
    drag = 0x80267BC + 4 * r
    # Reclaim only the replaced whole-stop paths, up to their join points.
    img.space(step + 4, step + 88)
    img.space(drag + 4, drag + 96)
    img.space(drag + 116, drag + 142)
    old = meta[path]["symbols"]
    edits = [(int(a, 16), int(b, 16), k) for a, b, k in meta[path]["edits"]]
    for a, b, k in edits:
        if k == "live group controls":
            img.space(a, b)
    # Remaining compressed glyph storage up to the first index, fixed parent images.
    lo, hi = (0x806EDE0, 0x806F484) if r else (0x8077978, 0x8077AD4)
    assert any(b == lo and k == "live group controls" for a, b, k in edits)
    assert any(a == hi and k == "glyph indices" for a, b, k in edits)
    img.space(lo, hi)
    if not r:
        # Unused tail of Test5's 516-byte receiver allocation at 0x80871cc.
        assert img.data[0x7B294:0x7B3D0] == b"\xff" * 316
        img.space(0x8087294, 0x80873D0)
        assert img.data[0x89C0C:0x89D00] == b"\xff" * 244
        img.space(0x8095C0C, 0x8095D00)
        img.space(0x8033248, 0x8033368)
        # Erased tail of the compressed OFF font, before its glyph table.
        assert img.read(img.read(0x807BEE4 + 16) + 4) == 0x807BD6C
        assert img.data[0x6F950:0x6FD68] == b"\xff" * 1048
        img.space(0x807B950, 0x807BD68)
        # Erased tails between pinned font tables and extension blocks.
        for a, end in [
            (0x8084420, 0x80844E0),
            (0x808D244, 0x808D300), (0x808DA48, 0x808DB00),
            (0x808DB6C, 0x808DC00), (0x808F630, 0x808F6D4),
            (0x808FC8C, 0x808FD00), (0x808FF6C, 0x8090000),
            (0x8090F58, 0x8091000), (0x8092980, 0x8092A00),
            (0x8093B4C, 0x8093C00), (0x8095350, 0x8095400),
            (0x80977D4, 0x8097858), (0x809B298, 0x809B3A8),
        ]:
            assert img.data[a-img.base:end-img.base] == b"\xff" * (end-a)
            img.space(a, end)
        for a, n in TEST7:
            img.space(a, a + n)
    for f, n in (
        [(0x8087180, 15), (0x808F488, 16), (0x8092E74, 17)]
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
            SRC / "digits.h",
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
            text = f.read_text()
            if r:
                text = text.replace("!PTR(0x1000fa78)", "!MEM8(0x1000fcda)")
            if f.name == "native.h":
                text = text.replace(
                    "static void label_font(",
                    "static __attribute__((noinline)) void label_font(",
                ).replace(
                    "static void fill(",
                    "static __attribute__((noinline)) void fill(",
                ).replace(
                    "static void fill_opa(",
                    "static __attribute__((noinline)) void fill_opa(",
                ).replace(
                    "static void label_font_align(",
                    "static __attribute__((noinline)) void label_font_align(",
                )
            if f.name in ("glyph.c", "glyphR.c"):
                text = text.replace("480-", "768-")

            def relocate(m):
                a = int(m[0], 16)
                if 0x1000F670 <= a <= 0x1000F720:
                    a -= 0x120
                return hex(RMAP.get(a, a) if r else a)

            (t / f.name).write_text(re.sub(r"0x[0-9a-fA-F]+", relocate, text))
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
            [f"-DIS_R={r}"],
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
    assert img.out[offset : offset + 4] == bytes.fromhex("2de90f50")
    rx = 0x802690E if r else 0x802690A
    img.write(
        rx,
        branch(rx, syms["direct_rx"]),
        "X3 F/O Direct EV",
        branch(rx, 0x80AA004 if r else 0x808D874),
    )
    for a, b, k in edits:
        if k == "preset font callbacks":
            img.write(a, word(syms["metric"] | 1) + word(syms["bitmap"] | 1), k)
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
        for a, k in RADIO.items():
            img.write(a, branch(a, syms[k], k in ("multi_rearm", "shoot6")), k)
        img.write(
            0x8086D6A,
            branch(0x8086D6A, syms["glyph_alloc_fb"], True),
            "glyph_alloc_fb",
            branch(0x8086D6A, 0x804B18C, True),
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
            assert not a % 4 and not any(x <= a < y for x, y in img.pool), (hex(a), k)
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
    assert img.out[offset : offset + 34] == bytes.fromhex(
        "20fb0e061f800ef8bfddf907df04f5cf10fccffd00f8e0071f00ff071ff8e0ffd7bd"
    )
    tf_site, tf_orig = (0x8018184, 0x8020F84) if r else (0x8018320, 0x8020EF4)
    img.write(
        tf_site,
        branch(tf_site, syms["multi_test_fire"], True),
        "multi_test_fire",
        branch(tf_site, tf_orig, True),
    )
    sn_site = 0x802CAA8 if r else 0x802CABC
    img.write(
        sn_site,
        branch(sn_site, syms["multi_set_next"], True) + bytes.fromhex("002f00bf"),
        "multi_set_next",
        bytes.fromhex("1abf042030703270"),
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
    bar = 0x80595EA - 124 * r
    for delta, before, after in [
        (-16, "4222", "5022"),
        (0, "c0f14600", "c0f16401"),
        (4, None, "00bf" * 10),
        (26, "491c", "00bf"),
        (38, "0522", "5022"),
        (50, "0528", "5028"),
    ]:
        img.write(
            bar + delta,
            bytes.fromhex(after),
            "Multi RX power bar",
            bytes.fromhex(before) if before else None,
        )
    lbar = 0x8059642 - 124 * r
    for delta, before, after in [
        (-14, "4222", "5022"),
        (0, "c0f14601", "c0f16401"),
        (4, None, "00bf" * 11),
        (28, "491c", "00bf"),
        (40, "0522", "5022"),
        (54, "0528", "5028"),
        (58, "0520", "5020"),
    ]:
        img.write(
            lbar + delta,
            bytes.fromhex(after),
            "Local Multi power bar",
            bytes.fromhex(before) if before else None,
        )
    lbar2 = 0x8059480 - 124 * r
    for delta, before, after in [
        (-16, "4222", "5022"),
        (0, "c0f14600", "c0f16401"),
        (4, None, "00bf" * 10),
        (26, "491c", "00bf"),
        (38, "0522", "5022"),
        (50, "1028", "5028"),
        (54, "1020", "5020"),
    ]:
        img.write(
            lbar2 + delta,
            bytes.fromhex(after),
            "Local Multi scene-0 power bar",
            bytes.fromhex(before) if before else None,
        )
    img.write(
        0x809FBDC,
        branch(0x809FBDC, syms["preserve_hidden"]),
        "Preserve hidden groups across sector rollover",
        branch(0x809FBDC, 0x80AA1D0 if r else 0x80A85D8),
    )
    sync = 0x802721C if r else 0x8027230
    assert img.data[sync-img.base+4:sync-img.base+14] == bytes.fromhex("032818bf70472de9f047")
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
    # sharing zoom_rel() with Multi zoom.
    if r:
        img.write(
            0x808B7B6,
            bytes.fromhex("0399") + branch(0x808B7B8, syms["gr_zoom_drag"], True) + bytes.fromhex("00bf") * 15,
            "Gr zoom linear relative drag (continue)",
        )
        img.write(
            0x808BDA0,
            bytes.fromhex("20460399") + branch(0x808BDA4, syms["gr_zoom_drag"], True) + bytes.fromhex("0de0"),
            "Gr zoom linear relative drag (start)",
        )
    else:
        img.write(
            0x80A6744,
            bytes.fromhex("4146") + branch(0x80A6746, syms["gr_zoom_drag"], True) + bytes.fromhex("00bf") * 15,
            "Gr zoom linear relative drag (continue)",
        )
        img.write(
            0x80A6D4E,
            bytes.fromhex("20464146") + branch(0x80A6D52, syms["gr_zoom_drag"], True) + bytes.fromhex("0de0"),
            "Gr zoom linear relative drag (start)",
        )
    img.finish(folder, syms)


def v100(m, folder):
    c = cfg[m]
    img = Image("v100/" + c["name"])
    B = img.base
    meta = json.loads((SRC / f"build/v100/{m}.json").read_text())
    old = meta["symbols"]
    nav = json.loads((H / "zoom_mounts.json").read_text())[m]
    # Keep the native TX role, busy and interrupt checks around the periodic sender.
    ml = dict(C=0x80824A4, F=0x8082494, N=0x80819A0, O=0x8081752, S=0x8082424)[m]
    img.write(ml, bytes.fromhex("00bf"), "TX Multi modeling light", bytes.fromhex("23d0" if m == "O" else "24d0"))
    lock = bytes.fromhex("0278002a1cbf0770f7740cd0")
    assert img.data.count(lock) == 1
    loc = img.data.index(lock) - 2
    assert img.data[loc + 1] == 0x48
    locked = img.read(B + ((loc + 4) & ~3) + 4 * img.data[loc])
    assert locked == c["ctrl"] + (0x86 if m == "N" else 0x88)
    # Limit the intact 26 px face to its ASCII prefix so CJK uses the preset fallback.
    preset_face = dict(C=0x808F46C, F=0x808F458, N=0x8080380, O=0x808E714, S=0x808F3E8)[m]
    clean_face = dict(C=0x8091644, F=0x8091630, N=0x807C860, O=0x80908EC, S=0x80915C0)[m]
    for face in (preset_face, clean_face):
        assert img.read(face + 4) == (B + c["glyph"] | 1)
        assert img.read(face + 8) == 0x5001A
    assert img.read(clean_face + 16) == clean_face + 24
    native_digits = c["fonts"][1][2] + 0x62370 - 0x4B868
    assert img.data[native_digits : native_digits + 8] == bytes.fromhex(
        "6200a02f2c3c02fb"
    )
    fraction = c["fonts"][1][2] + 0x5A064 - 0x4B868
    assert img.data[fraction + 44 : fraction + 48] == bytes.fromhex("0f1e00fe")
    [(left, right)] = [
        (a, b) for a, b, k in meta["edits"] if k == "Multi panel and transport"
    ]
    # Reserve a private descriptor and sparse cmap in the reclaimed panel region.
    assert left % 4 == 0 and img.read(clean_face + 32) == clean_face + 48
    copy = bytearray(img.data[clean_face + 24 - B : clean_face + 68 - B])
    start, _, gid, table, offsets, count, kind = struct.unpack_from("<IHHIIHB", copy, 24)
    assert (start, gid, offsets, count, kind) == (0x25, 1, 0, 74, 3)
    codes = struct.unpack_from("<74H", img.data, table - B)
    assert max(codes[:55]) < 0x7F - start <= min(codes[55:])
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
        )
    }
    # Same TEST tail as the native Gr picker. Verify the load before binding it.
    site = dict(C=0x869A, F=0x9206, N=0x840A, O=0x85B2, S=0x91FE)[m] + 10
    assert img.data[site + 1 : site + 8] == bytes.fromhex("480078002818bf")
    local_test = img.read(B + ((site + 4) & ~3) + 4 * img.data[site])
    assert (
        local_test
        == dict(C=0x2000058B, F=0x2000053C, N=0x2000054A, O=0x20000586, S=0x2000058C)[m]
    )
    const.update(
        LOCKED=locked,
        LOCAL_TEST=local_test,
        SLOT=dict(C=0x20000553, N=0x20000513, S=0x20000555, F=0x20000503, O=0x2000054D)[
            m
        ],
        SETTINGS=dict(C=0x2000133C, N=0x20001300, S=0x20001340, F=0x200012F0, O=0x2000133C)[
            m
        ],
        STROBE_KEEP=dict(C=0x20000537, F=0x200004E8, N=0x200004F8, O=0x20000532, S=0x20000538)[
            m
        ],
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
    assert img.data.count(prefix + suffix) == 1
    gr = img.data.index(prefix + suffix)
    assert img.data[gr - 252 : gr - 248] == bytes.fromhex("c0f16500")
    if m != "N":
        img.write(
            B + gr + 6, bytes.fromhex("7be7"), "Gr thirds shared clamp", suffix[:2]
        )
    for delta, target, op in [
        (556, "gr_thirds", "c9b2b2b3"),
        (534, "gr_tenths", "42b1642a"),
    ]:
        assert img.data[gr - delta : gr - delta + 4] == bytes.fromhex(op)
    calls = dict(
        grid_thirds=gr - 322,
        grid_tenths=gr - 488,
        navigate=c["nav"],
        native_full_sync=c["sync"] + 10,
        event_send=0x2D718 + dict(S=0x920, C=0x7D0, N=0, F=0x8B0, O=-0x24C)[m],
        scroll_by=dict(C=0x3DD44, N=0x3D570, S=0x3DE90, F=0x3DE20, O=0x3D324)[m]
        - 0x8000,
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
        invalid=dict(S=0x34D10, F=0x34CA0, C=0x34BC4, N=0x343F0, O=0x341A4)[m],
        multi_fire_orig=dict(C=0x80125E8, F=0x80133AC, N=0x8012534, O=0x80124A8, S=0x8013124)[m] - B,
        strobe_start_orig=dict(C=0x801D2B4, F=0x801D398, N=0x801C9B4, O=0x801C90C, S=0x801D4EC)[m] - B,
        zoom_hook2=dict(C=0x8084564, F=0x8084550, N=0x8082A40, O=0x808380C, S=0x80844E0)[m] - B,
        lv_event_orig=dict(C=0x80BFFA6, F=0x8084AB8, N=0x809E1FE, O=0x80BFFEC, S=0x80BCBD4)[m] - B,
        lv_label_set_text_fmt_native=dict(C=0x80394BA, F=0x8039596, N=0x8038CE6, O=0x8038A9A, S=0x8039606)[m] - B,
        lv_label_set_text_native=dict(C=0x8039444, F=0x8039520, N=0x8038C70, O=0x8038A24, S=0x8039590)[m] - B,
        lv_obj_set_style_text_color_native=dict(C=0x803E768, F=0x803E844, N=0x803DF94, O=0x803DD48, S=0x803E8B4)[m] - B,
    )
    defs = {k: B + a + 1 for k, a in calls.items()}
    # Only wrap the recursive child paint call in LVGL's redraw loop.
    draw_loop = bytes.fromhex("b068006850f824102846")
    assert img.data.count(draw_loop) == 1
    paint = B + img.data.index(draw_loop) + len(draw_loop)
    assert img.data[paint-B+4:paint-B+10] == bytes.fromhex("641ca045f5d8")
    native = dict(S=0x8047214, C=0x804703C, F=0x8047174, O=0x8046648, N=0x804689C)[m]
    defs["native_child_draw"] = native | 1
    # Use the exact same lv_group_focus_obj as the OEM Gr zoom entry.
    focus = dict(S=0x8036B60, C=0x8036A10, F=0x8036AF0, O=0x8035FF4, N=0x8036240)[m]
    call = (nav["switch"] & ~1) + 56
    assert img.data[call-B:call-B+4] == branch(call, focus, True)
    defs["focus_row"] = focus | 1
    # Settings top-left '<' back button lacked its 1-glyph arrow font, rendering a missing-glyph box.
    btn_pat = bytes.fromhex("2c210191262100910121")
    assert img.data.count(btn_pat) == 1
    back_bl = B + img.data.index(btn_pat) + 0x1e
    assert img.data[back_bl - 2 - B : back_bl - B] == bytes.fromhex("2846")
    def _bl_dst(pc):
        h1, h2 = struct.unpack_from("<HH", img.data, pc - B)
        S, i10, j1, j2, i11 = (h1 >> 10) & 1, h1 & 0x3ff, (h2 >> 13) & 1, (h2 >> 11) & 1, h2 & 0x7ff
        imm = (S << 24) | ((1 ^ j1 ^ S) << 23) | ((1 ^ j2 ^ S) << 22) | (i10 << 12) | (i11 << 1)
        return pc + 4 + (imm - (1 << 25) if S else imm)
    center_fn = _bl_dst(back_bl)
    stf_idx = img.data.rfind(bytes.fromhex("00220646"), 0, back_bl - B)
    assert stf_idx > 0 and _bl_dst(B + stf_idx + 10) == center_fn
    stf_fn = _bl_dst(B + stf_idx + 4)
    cmap_pat = bytes.fromhex("3c00000001000100000000000000000000000200")
    assert img.data.count(cmap_pat) == 1
    back_font = B + img.data.index(cmap_pat) - 0x30
    assert img.read(back_font) == img.read(B + font)
    const["BACK_FONT"] = back_font
    const["GR_FONT"] = dict(C=0x80BB9B8, F=0x80BB9A4, N=0x80BE31C, O=0x80BAC60, S=0x80BB934)[m]
    # Locate the protocol selector row's lv_obj_set_size call and clear LV_OBJ_FLAG_SCROLLABLE (0x10).
    proto_pat = bytes.fromhex("4ff4e6714e220746")
    assert img.data.count(proto_pat) == 1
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
    assert len(cf_hits) == 1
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
    assert img.data[refresh - B - 8:refresh - B] == bytes.fromhex("f8b5eff3108572b6")
    refresh_fn = dict(C=0x8081b10, F=0x8081afc, N=0x8081008, O=0x8080db8, S=0x8081a8c)[m]
    defs["lamp_refresh"] = refresh_fn | 1
    def unique(pattern):
        assert img.data.count(pattern) == 1, (m, pattern.hex())
        return B + img.data.index(pattern)

    # Match lv_anim_get and scroll_by's Y animation fields and callback literal.
    get = unique(bytes.fromhex("70b505460c460a48"))
    assert img.data[get-B+12:get-B+30] == bytes.fromhex("68b10168a94204d14168a14214bf002c70bd")
    defs["native_anim_get"] = get | 1
    scroll = calls["scroll_by"]
    assert img.data[scroll+0xfe:scroll+0x108] == bytes.fromhex("0891cde9091007480190")
    const["SCROLL_Y_CB"] = img.read(B + scroll + 0x124)
    assert const["SCROLL_Y_CB"] == unique(bytes.fromhex("826812b1528a524212b211440ab20021")) | 1
    # LVGL driver->draw_buf (+12), flushing and flushing_last (+16/+20).
    assert unique(bytes.fromhex("c26800211161c06841617047")) == B + c["ready"]
    unique(bytes.fromhex("4ff00108c4f8108078680068c068816911f0010f19bf806910f0020f0020606118bfc4f81480"))
    # lv_disp_get_default and the active root at disp + 16 in the refresh path.
    assert img.data[c["ready"]+14:c["ready"]+20] == bytes.fromhex("0148c0687047")
    unique(bytes.fromhex("002e04bf7868066931462046"))
    defs["native_display"] = (B + c["ready"] + 14) | 1
    overlay = _bl_dst(unique(bytes.fromhex("d5f88400b8b9")) + 6)
    assert img.read(overlay + 0xe0) == c["screen"]
    assert img.read(overlay + 14) == 0x1084f8d4  # SCREEN + 0x84
    # Intercept only the tail of the 250 ms timer, after its housekeeping.
    snap = unique(bytes.fromhex("10b5104c00206070"))
    assert img.read(snap + 0x4c) == snap | 1 and img.read(snap + 0x54) == nav["gr_list"]
    assert img.data[snap-B+0x34:snap-B+0x40] == bytes.fromhex("b4f9221001220068bde81040")
    restore = 0x80bd452
    assert img.data[restore-B-6:restore-B] == bytes.fromhex("204641460022")
    scroll_y = _bl_dst(restore)
    assert img.data[scroll_y-B:scroll_y-B+10] == bytes.fromhex("70b50e46154604460849")
    assert img.read(scroll_y + 0x2c) == const["SCROLL_Y_CB"]
    defs.update(native_scroll_y=scroll_y | 1, native_anim_del=_bl_dst(scroll_y + 10) | 1)
    # Native VPM2 journal. Offsets below are relative to the shared TX gate.
    gate = unique(bytes.fromhex("0648007803281cbf002070470448007800f00300023818bf01207047")
                  + word(c["role"]) + word(c["ctrl"]) + bytes.fromhex("014601200022ffe7"))
    base = gate - 0xe9d8
    render = unique(bytes.fromhex("2de9f04f8db08346")) + 0x14
    clear = unique(bytes.fromhex("0720022908bf0620")) + 8
    clear_fn = _bl_dst(clear)
    assert img.data[clear_fn - B + 4:clear_fn - B + 10] == bytes.fromhex("894c61790029")
    clear_model = clear + 0x30
    assert img.data[clear_model - B - 4:clear_model - B] == bytes.fromhex("2846ff21")
    defs.update(preset_clear_model=_bl_dst(clear_model) | 1, preset_query=base + 0xe695, preset_native=base + 0xe6b3,
                preset_commit=base + 0xe9fd, preset_latest=base + 0xe745,
                preset_gr_store=base + 0xea6f, preset_finish=base + 0xeb59)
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
            assert img.data[start : start + len(original)] == original
            defs.update(
                lamp_power=c["power"],
                clamp_body=B + start + 5,
                store_body=B + start + 21,
            )
            sources.append(H / "body.S")
            options.append("-DBODY_" + m)
        syms = link(img, t, sources, defs, "display", options)
        sync = c["sync"]
        assert img.data[sync+4:sync+12] == bytes.fromhex("032818bf704770b5")
        assert img.read(B + sync + 4 + 4 * img.data[sync]) == c["role"]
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
    img.write(paint, branch(paint, syms["multi_child_draw"], True),
              "Multi list paint clip", branch(paint, native, True))
    img.write(back_bl, branch(back_bl, syms["settings_back_lbl"], True),
              "Settings back arrow font", branch(back_bl, center_fn, True))
    img.write(proto_bl, branch(proto_bl, syms["proto_row_size"], True),
              "Protocol row non-scrollable", branch(proto_bl, proto_set_size, True))
    # Select the Gr content tree at construction, before the first refresh.
    # The later mode check still initializes native Multi count/rate state.
    anchor = bytes.fromhex("9c21daf8a401")
    assert img.data.count(anchor) == 1
    site = img.data.index(anchor) - 84
    assert img.data[site - 6 : site] == bytes.fromhex("02294ff00101")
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
        assert ml_rlen <= 16, (m, hex(ml_font33), ml_rlen)
        assert struct.unpack_from("<HH", img.data, ml_font33 - B + 8) == (33, 7)
        assert struct.unpack_from("<HH", img.data, ml_fb - B + 8) == (29, 3)
        img.write(
            ml_font33,
            img.data[ml_fb - B : ml_fb - B + 24],
            "Uniform Modeling Lamp group font (29px fallback)",
            img.data[ml_font33 - B : ml_font33 - B + 24],
        )
    # Enable Preset(6), Modeling(8), and Select(10) in Multi menu while keeping Shoot(5) disabled and Link(11) panel-owned.
    menu_pat = bytes.fromhex("b8f1010f05d199f8000000f003000228")
    assert img.data.count(menu_pat) == 1
    msite = B + img.data.index(menu_pat) + 6
    img.write(
        msite,
        bytes.fromhex("2846") + branch(msite + 2, syms["menu_tile_ok"], True) + bytes.fromhex("002800bf"),
        "Multi menu enables Preset/Modeling/Select",
        menu_pat[6:],
    )
    helper_pat = bytes.fromhex("023818bf01207047")
    helpers, pos = [], 0
    while True:
        idx = img.data.find(helper_pat, pos)
        if idx < 0:
            break
        helpers.append(B + idx)
        pos = idx + 2
    assert len(helpers) >= 8
    # helpers[0] is Gr list paint and helpers[2] is Gr Link callback; unlock the Preset/Modeling/Select helpers.
    for h in [helpers[1], *helpers[3:]]:
        img.write(h, bytes.fromhex("0120704700bf00bf"), "Allow Preset/Modeling/Select in Multi", helper_pat)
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
    bleq_test = dict(C=0x80106BC, F=0x8011228, N=0x801042C, O=0x80105D4, S=0x8011220)[m]
    assert img.data[bleq_test - 2 - B : bleq_test - B] == bytes.fromhex("08bf")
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
    for lo, hi, k in meta["edits"]:
        if k in (
            "V100 request guard",
            "swipe",
            "input_gate",
            "end_contact",
            "defer_panel",
            "sender_load",
            "request",
        ):
            assert img.data[lo:hi] == img.out[lo:hi]
    img.finish(folder, syms)


if __name__ == "__main__":
    assert __debug__ and subprocess.check_output([zig, "version"]).strip() == b"0.16.0"
    for model in sys.argv[1:] or ["0", "1", *cfg]:
        if model in ("0", "1"):
            it(int(model), H / "output")
        else:
            v100(model, H / "output")
