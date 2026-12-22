"""V100 (C/F/N/O/S) 5-mount firmware builder and sub-MCU Sony MI clamp."""

import hashlib, json, re, shutil, struct, subprocess, tempfile
from pathlib import Path
from toolchain import (
    H, SRC, V, cfg, Image, link, _sony_clamp_tramp,
    require, zig, sha, word, branch, branch_target, contents, iter_sections,
    source_digest, manifest, fix_local, VABI,
    TEST, LOCAL, STROBE, KEEP, SCROLL_BY, INVALID,
)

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

def patch_v100s_sony_clamp(img):
    # Clamp Sony MI hotshoe power return (M + Multi) to <= 80 (1/256) in the
    # embedded V100S Sony sub-MCU Cortex-M0 image [0xF0000:] (ROM base 0x08002000).
    # Cave uses architecturally reserved Cortex-M0 vector slots 4..7 (0x08002010..0x0800201F).
    slice_off, rom_base = 0xF0000, 0x08002000
    hook_va, cave_va, divmod_va = 0x0800810A, 0x08002010, 0x080022B2
    hook_off = slice_off + (hook_va - rom_base)
    cave_off = slice_off + (cave_va - rom_base)
    tramp = _sony_clamp_tramp(divmod_va)
    require(img.data[hook_off : hook_off + 4] == branch(hook_va, divmod_va, True),
            f"{img.name} V100S sub-MCU div10 hook mismatch")
    require(img.data[cave_off : cave_off + len(tramp)] == b"\x00" * len(tramp),
            f"{img.name} V100S sub-MCU clamp cave non-zero")
    img.out[hook_off : hook_off + 4] = branch(hook_va, cave_va, True)
    img.out[cave_off : cave_off + len(tramp)] = tramp


def v100(m, folder):
    c = cfg[m]
    img = Image("v100/" + c["name"])
    B = img.base
    helpers = menu_offsets(m, img.data)
    meta = img.baseline
    old = meta["symbols"]
    nav = json.loads((H / "zoom_mounts.json").read_text())[m]
    # Keep the native TX role, busy and interrupt checks around the periodic sender.
    ml = VABI.ML_HANDLER[m]
    img.write(ml, bytes.fromhex("00bf"), "TX Multi modeling light", bytes.fromhex("23d0" if m == "O" else "24d0"))
    lock = bytes.fromhex("0278002a1cbf0770f7740cd0")
    require(img.data.count(lock) == 1, img.name)
    loc = img.data.index(lock) - 2
    require(img.data[loc + 1] == 0x48, img.name)
    locked = img.read(B + ((loc + 4) & ~3) + 4 * img.data[loc])
    require(locked == VABI.locked_addr(m, c["ctrl"]), img.name)
    # Limit the intact 26 px face to its ASCII prefix so CJK uses the preset fallback.
    preset_face = VABI.PRESET_FACE[m]
    clean_face = VABI.CLEAN_FACE[m]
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
        SLOT=VABI.SLOT[m],
        SETTINGS=VABI.SETTINGS[m],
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
        event_send=0x2D718 + VABI.EVENT_SEND_OFF[m],
        scroll_by=SCROLL_BY[m] - 0x8000,
        move_children_by=VABI.MOVE_CHILDREN_BY[m]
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
        multi_fire_orig=VABI.MULTI_FIRE_ORIG[m] - B,
        strobe_start_orig=STROBE[m] - B,
        zoom_hook2=VABI.ZOOM_HOOK2[m] - B,
        lv_event_orig=VABI.LV_EVENT_ORIG[m] - B,
        lv_label_set_text_fmt_native=VABI.LV_LABEL_SET_TEXT_FMT[m] - B,
        lv_label_set_text_native=VABI.LV_LABEL_SET_TEXT[m] - B,
        lv_obj_set_style_text_color_native=VABI.LV_OBJ_SET_TEXT_COLOR[m] - B,
    )
    defs = {k: B + a + 1 for k, a in calls.items()}
    # Only wrap the recursive child paint call in LVGL's redraw loop.
    draw_loop = bytes.fromhex("b068006850f824102846")
    require(img.data.count(draw_loop) == 1, img.name)
    paint = B + img.data.index(draw_loop) + len(draw_loop)
    require(img.data[paint-B+4:paint-B+10] == bytes.fromhex("641ca045f5d8"), img.name)
    native = VABI.NATIVE_CHILD_DRAW[m]
    defs["native_child_draw"] = native | 1
    # Use the exact same lv_group_focus_obj as the OEM Gr zoom entry.
    focus = VABI.FOCUS_ROW[m]
    call = (nav["switch"] & ~1) + 56
    require(img.data[call-B:call-B+4] == branch(call, focus, True), img.name)
    defs["focus_row"] = focus | 1
    # Settings top-left '<' back button lacked its 1-glyph arrow font, rendering a missing-glyph box.
    btn_pat = bytes.fromhex("2c210191262100910121")
    require(img.data.count(btn_pat) == 1, img.name)
    back_bl = B + img.data.index(btn_pat) + 0x1e
    require(img.data[back_bl - 2 - B : back_bl - B] == bytes.fromhex("2846"), img.name)
    def _bl_dst(pc):
        return branch_target(img.data, pc - B, pc)
    center_fn = _bl_dst(back_bl)
    stf_idx = img.data.rfind(bytes.fromhex("00220646"), 0, back_bl - B)
    require(stf_idx > 0 and _bl_dst(B + stf_idx + 10) == center_fn, img.name)
    stf_fn = _bl_dst(B + stf_idx + 4)
    cmap_pat = bytes.fromhex("3c00000001000100000000000000000000000200")
    require(img.data.count(cmap_pat) == 1, img.name)
    back_font = B + img.data.index(cmap_pat) - 0x30
    require(img.read(back_font) == img.read(B + font), img.name)
    const["BACK_FONT"] = back_font
    const["GR_FONT"] = VABI.GR_FONT[m]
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
    refresh_fn = VABI.REFRESH_FN[m]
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
    callback = VABI.GRID_CALLBACK[m]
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
    menu_key = B + VABI.MENU_KEY[m]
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
    ml_font33 = None if m == "N" else const["GR_FONT"]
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
    gr_addr, gr_before, gr_after = VABI.GR_TF[m]
    img.write(
        gr_addr,
        bytes.fromhex(gr_after),
        "Do not pre-flash when M is OFF on Gr TEST",
        bytes.fromhex(gr_before),
    )
    # Guard V100 Multi local fire against U(POWER)==255 (M=OFF) out-of-bounds pulse table read.
    mf_site = VABI.MF_SITE[m]
    mf_orig = B + calls["multi_fire_orig"]
    img.write(
        mf_site,
        branch(mf_site, syms["multi_fire_guard"], True),
        "Guard V100 Multi local fire when M is OFF",
        branch(mf_site, mf_orig, True),
    )
    # Fix 2: Allow drawer taps while Zoom page is open and exit Zoom cleanly on Gr<->Multi toggle.
    bw_hook2 = VABI.BW_HOOK2[m]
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
    stop_cmp3 = VABI.STOP_CMP3[m]
    img.write(
        stop_cmp3,
        bytes.fromhex("10bd00bf00bf"),
        "Do not broadcast 0x21 strobe abort on local stop",
        bytes.fromhex("032818bf10bd"),
    )
    # Fix 6B: Format native Multi decimal label (+0.x, white) on RX and on-camera screens.
    frac_bl = VABI.FRAC_BL[m]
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
    if m == "S":
        patch_v100s_sony_clamp(img)
    img.finish(folder, syms)


