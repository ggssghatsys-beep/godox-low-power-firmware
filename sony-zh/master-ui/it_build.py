"""iT32 / iT32R firmware builder (including X5N 16-group and X5S Sony MI clamp)."""

import hashlib, json, re, shutil, struct, subprocess, tempfile
from pathlib import Path
from toolchain import (
    H, SRC, V, Image, link, dictionary, _sony_clamp_tramp,
    require, zig, sha, word, IT_GLYPH_BYTES, PARENT_GLYPH_BYTES,
    branch, branch_target, contents, iter_sections,
    check_glyphs, source_digest, manifest, parents,
)
from it_map import (
    TEST7, RADIO, RMAP, IT_ROM, rom_calls, prepare_source, SCRATCH,
)

X5N_HOOKS = (
    (0x08006EF2, bytes.fromhex("00f0d1fd"), "ext16_pogo_acked"),
    (0x08007216, bytes.fromhex("01f06ffa"), "ext16_lookup"),
    (0x08007396, bytes.fromhex("704b2e33"), "rx_buf_mid"),
    (0x0800742C, bytes.fromhex("4a4d2e35"), "rx_buf_last"),
    (0x08007DE6, bytes.fromhex("1b4b0022"), "ext16_pogo_overlay"),
    (0x08007ECA, bytes.fromhex("e02b78d0"), "ext16_dispatch"),
)


def patch_x5n(img):
    # Assemble x5_ext16.S (origin 0x08006ef0) for Cortex-M0 and patch the 32 KiB
    # X5N slice [0xA0000:0xA8000] (ROM base 0x08002000).
    with tempfile.TemporaryDirectory() as td:
        obj = Path(td) / "x5_ext16.o"
        subprocess.run(
            [zig, "cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m0",
             "-mthumb", "-c", str(H / "x5_ext16.S"), "-o", str(obj)],
            check=True,
        )
        raw = obj.read_bytes()
    text = None
    for name, _, sec_data in iter_sections(raw):
        require(name not in (".rel.text", ".rela.text"), f"{img.name} unexpected X5N relocation")
        if name == ".text":
            text = sec_data
    require(text is not None, f"{img.name} missing X5N .text")
    origin, rom_base, slice_off = 0x08006EF0, 0x08002000, 0xA0000
    for addr, expected, label in X5N_HOOKS:
        off = slice_off + (addr - rom_base)
        require(img.data[off : off + 4] == expected, f"{img.name} X5N {label} mismatch at {addr:#x}")
        img.out[off : off + 4] = text[addr - origin : addr - origin + 4]
    cave = text[0x08009400 - origin :]
    cave_off = slice_off + (0x08009400 - rom_base)
    require(len(cave) <= 0xC00 and img.data[cave_off : cave_off + len(cave)] == b"\xff" * len(cave),
            f"{img.name} X5N cave overflow or non-FF")
    img.out[cave_off : cave_off + len(cave)] = cave




def patch_x5s_sony_clamp(img):
    # Clamp Sony MI hotshoe power return (M + Multi) to <= 80 (1/256) in the
    # 40 KiB X5S Cortex-M0 slice [0xC1000:0xCB000] (ROM base 0x08002000).
    slice_off, rom_base = 0xC1000, 0x08002000
    hook_va, cave_va, divmod_va = 0x0800A264, 0x0800BE50, 0x080022D8
    hook_off = slice_off + (hook_va - rom_base)
    cave_off = slice_off + (cave_va - rom_base)
    tramp = _sony_clamp_tramp(divmod_va)
    require(img.data[hook_off : hook_off + 4] == branch(hook_va, divmod_va, True),
            f"{img.name} X5S div10 hook mismatch")
    require(img.data[cave_off : cave_off + len(tramp)] == b"\xff" * len(tramp),
            f"{img.name} X5S clamp cave non-FF")
    img.out[hook_off : hook_off + 4] = branch(hook_va, cave_va, True)
    img.out[cave_off : cave_off + len(tramp)] = tramp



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
            H / "it_abi.h",
            H / "it_drawer.h",
            H / "it_link.h",
            H / "it_gr.h",
            H / "it_z63.h",
            H / "ui.c",
            H / "ttl10.c",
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
                "ttl10.c",
                H / "ring.S",
                "ui.c",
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
                native_b0_post=(0x801D0E0 if r else 0x801D13C) | 1,
                it_nikon_fec=(0x801726C if r else 0x80173B4) | 1,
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
    b0_site, b0_orig = (0x801D06C, 0x801D0E0) if r else (0x801D0C8, 0x801D13C)
    img.write(
        b0_site,
        branch(b0_site, syms["z63_b0_apply"], True),
        "Z63 0xB8 Pogo 0xB0 apply",
        branch(b0_site, b0_orig, True),
    )
    patch_x5n(img)
    patch_x5s_sony_clamp(img)
    for address, size in ((reset, reset_size), (arrow, 32)):
        offset = address - img.base
        require(img.out[offset:offset + size] == img.data[offset:offset + size], img.name)
    require(img.out.count(img.data[arrow - img.base:arrow - img.base + 32]) == 1, img.name)
    img.finish(folder, syms)


