"""Build the compact iT32 preset, zoom, and power-settings test image."""

from argparse import ArgumentParser
from hashlib import md5, sha256
from pathlib import Path
from struct import pack, pack_into, unpack_from
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile


BASE = 0x0800C000
CODE = 0x080A2B00
APP_END = BASE + 0xA0000
PATCH_RANGES = (
    # Reuse the redundant receiver bitmap and the retired preset implementation.
    (".reclaim_menu", 0x0809DB00, 0x0809DB58),
    (".reclaim_receiver", 0x0809E8C4, 0x0809EE0C),
    (".reclaim_drag", 0x0809F868, 0x0809FBDC),
    (".reclaim_group", 0x0809FBE4, 0x0809FCA4),
    (".reclaim_journal", 0x0809FCA8, 0x080A005C),
    (".text", CODE, APP_END),
)
BASELINE_SHA = "650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb"
ROOT = Path(__file__).resolve().parent
SOURCES = ("it32_zoom_step.c", "selective_radio.c", "selective_radio.h", "it32_zoom_step_hooks.S", "it32_zoom_step.ld", "link_zh_font.h", "follow_zh_font.h")
BIN = "iT32_V1.18.bin"


def branch(at, target, link=False):
    delta = target - at - 4
    assert delta % 2 == 0 and -(1 << 24) <= delta < 1 << 24
    sign = (delta >> 24) & 1
    j1 = 1 ^ ((delta >> 23) & 1) ^ sign
    j2 = 1 ^ ((delta >> 22) & 1) ^ sign
    return pack("<HH", 0xF000 | (sign << 10) | ((delta >> 12) & 0x3FF),
                (0xD000 if link else 0x9000) | (j1 << 13) | (j2 << 11) |
                ((delta >> 1) & 0x7FF))


def read_elf(path):
    image = path.read_bytes()
    assert image[:7] == b"\x7fELF\x01\x01\x01" and unpack_from("<H", image, 18)[0] == 40
    offset = unpack_from("<I", image, 32)[0]
    entry_size, count, name_index = unpack_from("<HHH", image, 46)
    sections = [unpack_from("<10I", image, offset+i*entry_size) for i in range(count)]

    def data(section):
        return image[section[4]:section[4]+section[5]]

    def string(blob, index):
        return blob[index:blob.index(b"\x00", index)].decode("ascii")

    names = data(sections[name_index])
    by_name = {string(names, s[0]): s for s in sections}
    payloads = {}
    for name, start, end in PATCH_RANGES:
        section = by_name[name]
        assert section[1] == 1 and section[3] == start and 0 < section[5] <= end - start, name
        payloads[start] = data(section)
    assert {name for name, s in by_name.items() if s[2] & 2 and s[5]} == {
        name for name, _, _ in PATCH_RANGES
    }
    table = by_name[".symtab"]
    entries = data(table)
    strings = data(sections[table[6]])
    symbols = {}
    for i in range(0, len(entries), table[9]):
        name, value, _, flags = unpack_from("<IIIB", entries, i)
        if name and (flags & 0xF) in (1, 2):
            symbols[string(strings, name)] = value & ~1
    return payloads, symbols


def write_zoom_font_header(image, path):
    """Make the five bold Zoom glyphs from the stock 20 px face, offline."""
    font = 0x08078024 - BASE
    describe, bitmap_callback, height, baseline, attrs, data, _, _ = unpack_from(
        "<IIHHIIII", image, font
    )
    bitmap, glyphs, maps, _, _, flags, _ = unpack_from("<IIIIHHI", image, data - BASE)
    assert flags & 0xFE00 == 0x0800
    ranges = [unpack_from("<IHHIIHBx", image, maps - BASE + 20 * i)
              for i in range(flags & 0x1FF)]
    chars = "AOTUm"
    output = bytearray()
    records = []
    advances = {}
    for char in chars:
        code = ord(char)
        start, _, first, _, _, _, _ = next(row for row in ranges
                                          if row[-1] == 2 and row[0] <= code < row[0] + row[1])
        index = first + code - start
        offset, advance, width, rows, left, bottom = unpack_from(
            "<IIHHhh", image, glyphs - BASE + 16 * index
        )
        raw = image[bitmap - BASE + offset : bitmap - BASE + offset + (width * rows + 1) // 2]
        alpha = [(raw[i // 2] >> (4 * (1 - i % 2))) & 15 for i in range(width * rows)]
        bold = []
        for y in range(rows):
            # Widen each stroke by a pixel and preserve antialiasing at 2 bpp.
            row = [0, *alpha[y * width : (y + 1) * width], 0]
            bold.extend((max(a, b) + 2) // 5 for a, b in zip(row, row[1:]))
        first_glyph = "[ZOOM_LABEL_FIRST] = " if not records else ""
        records.append(f"    {first_glyph}{{{len(output)}, {advance + 16}, {width + 1}, {rows}, {left}, {bottom}}}, /* {char} */")
        advances[char] = (advance + 24) // 16
        bold.extend([0] * (-len(bold) % 4))
        output.extend((a << 6) | (b << 4) | (c << 2) | d for a, b, c, d in
                      zip(bold[::4], bold[1::4], bold[2::4], bold[3::4]))
    auto_width = sum(advances[c] for c in "AUTO")
    mm_width = 2 * advances["m"]
    path.with_name("zoom_label_glyphs.inc").write_text("\n".join(records) + "\n", encoding="ascii")
    lines = [
        "/* Bold subset derived from the stock iT32 20 px face. */",
        f"enum {{ ZOOM_AUTO_ADVANCE = {auto_width}, ZOOM_MM_WIDTH = {mm_width} }};",
        "static const uint8_t zoom_label_bitmaps[] = {",
        *("    " + " ".join(f"0x{v:02x}," for v in output[i:i + 16]) for i in range(0, len(output), 16)),
        "};",
        "static const uint16_t zoom_label_codes[] = {" + ", ".join(str(ord(c) - 65) for c in chars) + "};",
        "static const ZoomLabelCmap zoom_label_cmap = {65, 45, ZOOM_LABEL_FIRST, zoom_label_codes, NULL, 5, 3};",
        "static const ZoomLabelData zoom_label_data = {",
        "    zoom_label_bitmaps, ui_glyphs, &zoom_label_cmap, NULL, 0, 0x0401, NULL",
        "};",
        "static const ZoomLabelFont zoom_label_font = {",
        f"    {describe:#010x}, {bitmap_callback:#010x}, {height}, {baseline}, {attrs:#010x}, &zoom_label_data, NULL, NULL",
        "};",
    ]
    path.write_text("\n".join(lines) + "\n", encoding="ascii")


def compile_overlay(zig, baseline, selective_radio=False):
    with TemporaryDirectory() as directory:
        directory = Path(directory)
        elf = directory / "overlay.elf"
        write_zoom_font_header(baseline, directory / "zoom_label_font.h")
        cmd = [str(zig), "cc", "-target", "thumb-freestanding-eabi", "-mcpu=cortex_m4",
               "-Oz", "-mllvm", "-enable-machine-outliner=always", "-g", "-ffreestanding", "-fno-builtin", "-fno-stack-protector", "-nostdlib",
               "-fno-unwind-tables", "-fno-asynchronous-unwind-tables", "-Wl,--no-gc-sections",
               "-Wl,-e,logical_touch_hook", f"-Wl,-T,{ROOT/'it32_zoom_step.ld'}",
               "-I", str(ROOT), "-I", str(directory)]
        if selective_radio:
            cmd.append("-DSELECTIVE_RADIO_ENABLE=1")
            cmd.append(str(ROOT/"selective_radio.c"))
        cmd.extend([str(ROOT/"it32_zoom_step.c"), str(ROOT/"it32_zoom_step_hooks.S"),
                    "-o", str(elf)])
        run(cmd, check=True)
        return read_elf(elf)


def reuse_receiver_digits(image):
    """Point the existing RX fallback at the stock 20px LVGL digit bitmaps."""
    digit_font = 0x08078024
    receiver_fallback = 0x0809EEFC
    glyph = "<IIHHhh"

    def u32(address):
        return unpack_from("<I", image, address - BASE)[0]

    source_data = u32(digit_font + 16)
    source_bitmap, source_records, source_maps, _, _, source_flags, _ = unpack_from(
        "<IIIIHHI", image, source_data - BASE
    )
    receiver_data = u32(receiver_fallback + 16)
    old_bitmap, receiver_records, receiver_map, _, _, receiver_flags, _ = unpack_from(
        "<IIIIHHI", image, receiver_data - BASE
    )
    assert old_bitmap == 0x0809E8C4 and receiver_records == 0x0809EE0C
    assert source_flags & 0xFE00 == receiver_flags & 0xFE00 == 0x0800
    # The stock ASCII cmap contains a contiguous digit block.
    start, span, first, _, _, _, kind = unpack_from(
        "<IHHIIHBx", image, source_maps + 20 - BASE
    )
    assert kind == 2 and start <= ord("0") <= ord("9") < start + span
    rx_start, rx_span, rx_first, _, _, rx_count, rx_kind = unpack_from(
        "<IHHIIHBx", image, receiver_map - BASE
    )
    assert (rx_start, rx_span, rx_first, rx_count, rx_kind) == (48, 10, 1, 10, 3)

    for digit in range(10):
        source_index = first + ord("0") + digit - start
        offset, _, width, height, _, _ = unpack_from(
            glyph, image, source_records - BASE + source_index * 16
        )
        out = receiver_records - BASE + (rx_first + digit) * 16
        _, advance, _, old_height, _, bottom = unpack_from(glyph, image, out)
        assert height == old_height == 20
        # Preserve the receiver's advance and baseline while centering the stock ink.
        left = round((advance / 16 - width) / 2)
        pack_into(glyph, image, out, offset, advance, width, height, left, bottom)

    pack_into("<I", image, receiver_data - BASE, source_bitmap)


def build(baseline, payloads, symbols, selective_radio=False):
    assert sha256(baseline).hexdigest() == BASELINE_SHA
    image = bytearray(baseline)
    reuse_receiver_digits(image)
    record_validator = 0x0809DA70 - BASE
    assert image[record_validator:record_validator+4] == bytes.fromhex("806848b1")
    assert payloads.keys() == {start for _, start, _ in PATCH_RANGES}
    assert sha256(image[0x91b00:0x91b58]).hexdigest() == "10f9d818482e62a11d49a1195c697e54332d655530515a4bbaa49c71e57694bf"
    for name, start, end in PATCH_RANGES:
        payload = payloads[start]
        assert 0 < len(payload) <= end - start, name
        offset = start - BASE
        if start == CODE:
            assert image[offset:offset+len(payload)] == b"\xff"*len(payload)
        image[offset:offset+len(payload)] = payload

    def patch(at, expected, value):
        offset = at-BASE
        assert image[offset:offset+len(expected)] == expected, hex(at)
        assert len(value) == len(expected)
        image[offset:offset+len(value)] = value

    # Overlay boot and factory reset now own the increment. Stock writes these
    # defaults again on mount/group initialization, including after settings load.
    for at, expected in ((0x08015214, "8cf80020"), (0x0801535e, "0270"), (0x08023f6a, "1370")):
        old = bytes.fromhex(expected)
        patch(at, old, bytes.fromhex("00bf") * (len(old) // 2))

    patch(0x080510AE, bytes.fromhex("6846eff7f2fd"),
          branch(0x080510AE, symbols["menu_load_dispatch"]) + bytes.fromhex("00bf"))
    patch(0x08015AEC, bytes.fromhex("287806eb8000"),
          branch(0x08015AEC, symbols["drawer_restore_first"]) + bytes.fromhex("00bf"))
    hooks = (
        (0x0805DDD8, branch(0x0805DDD8, 0x0804842C, True), "menu_initial_focus", True),
        (0x0802D736, branch(0x0802D736, 0x08050DB4, True), "menu_sender_load", True),
        (0x08029CA0, bytes.fromhex("0021807a"), "sony_b6_prepare_flag", True),
        (0x080287F6, bytes.fromhex("8df81700"), "sony_d0_report", True),
        (0x0804B36C, branch(0x0804B36C, 0x08053686, True), "init_settings", True),
        (0x080496E0, bytes.fromhex("20680069"), "logical_touch_hook", False),
        (0x0803B670, bytes.fromhex("2de9f047"), "encoder_read", False),
        (0x0804E98C, branch(0x0804E98C, 0x080478E0, True), "draw_post", True),
        (0x08058B86, branch(0x08058B86, 0x080478E0, True), "draw_post", True),
        (0x08027722, branch(0x08027722, 0x080A249C), "idle_zoom_hook", False),
        (0x0802E69E, bytes.fromhex("08467047"), "power_limit_hook", False),
        (0x0802A1D4, bytes.fromhex("0748fa21"), "before_power_commit", False),
        (0x080592FC, bytes.fromhex("00268146"), "native_gr_progress_hook", False),
        (0x0805974A, bytes.fromhex("c6ebc600"), "native_bar_sync_hook", False),
        (0x08025882, bytes.fromhex("13f801b0"), "native_slider_power_hook", False),
        (0x0809D0A4, bytes.fromhex("10b50446"), "sender_touch_action", False),
        (0x0809DC92, bytes.fromhex("f0b581b0"), "set_d_bars_c", False),
        (0x0809DEE8, bytes.fromhex("c0f16500"), "numeric_bar_width_hook", False),
        (0x0809DE6E, bytes.fromhex("e0690078"), "numeric_badge_background_hook", False),
        (0x0809DEAC, bytes.fromhex("e0690078"), "numeric_controls_hook", False),
        (0x0809DF46, bytes.fromhex("e0690078"), "numeric_badge_text_hook", False),
        (0x0809DF9C, bytes.fromhex("e0690078"), "numeric_readout_hook", False),
        (0x0809DBF2, bytes.fromhex("816a0029"), "ext_refresh_hook", False),
        (0x08024FD0, bytes.fromhex("2de9f843"), "native_badge_refresh_hook", False),
        (0x080253EC, bytes.fromhex("26f067fe"), "native_gr_visibility_hook", True),
        (0x080254B8, bytes.fromhex("6ff00109"), "native_gr_layout_hook", False),
        (0x08020010, bytes.fromhex("2de9f84f"), "zoom_manual_label_guard", False),
        (0x08021C28, bytes.fromhex("2de9f843"), "zoom_off_label_guard", False),
        (0x080300F8, bytes.fromhex("2de9f84f"), "zoom_ttl_label_guard", False),
        (0x0804AB8C, bytes.fromhex("70b50d46"), "stock_label_text_guard", False),
        (0x0804AC0A, bytes.fromhex("0fb470b5"), "stock_label_format_guard", False),
        (0x0804AC72, bytes.fromhex("70b50646"), "stock_label_static_guard", False),
        (0x0809E496, bytes.fromhex("dff86c02"), "ext_slide_scale_hook", False),
        (0x0809E2D2, bytes.fromhex("b8f16000"), "numeric_drag_scale_hook", False),
        (0x0803F770, bytes.fromhex("62f036bc"), "adaptive_press_hook", False),
        (0x0803F9EC, bytes.fromhex("62f0a8bb"), "adaptive_release_hook", False),
        (0x0802D42A, branch(0x0802D42A, 0x0803CDFC), "wireless_back_hook", False),
        (0x0802D760, branch(0x0802D760, 0x0805D144, True), "scene3_construct_hook", True),
        (0x0802D7F4, branch(0x0802D7F4, 0x0805D6EC, True), "scene11_construct_hook", True),
        (0x08015A22, bytes.fromhex("d8f8b400"), "drawer_fresh_open_hook", False),
        (0x08016150, bytes.fromhex("34f01cfd"), "configure_native_link_card", True),
        (0x0803B3CC, bytes.fromhex("30780128"), "configure_native_link_card", True),
        (0x08015E60, bytes.fromhex("38480078"), "link_card_activate_hook", False),
        (0x0809DB5E, branch(0x0809DB5E, 0x0804E398), "after_master_load", False),
        (0x0809F864, branch(0x0809F864, 0x0809F874), "journal_load", False),
        (0x0809FBDC, branch(0x0809FBDC, 0x0809FC66), "storage_preserve_sector", False),
        (0x0809FBE0, branch(0x0809FBE0, 0x0809FC7A), "storage_factory_erase", False),
        (0x0809FCA4, bytes.fromhex("2de9f047"), "preset_handler", False),
        (0x0802F28E, bytes.fromhex("f05c0028"), "screen_standby_tick_hook", False),
        (0x08040966, bytes.fromhex("94f83910"), "screen_standby_load_clamp", False),
        (0x0805CBDA, bytes.fromhex("052fefd3"), "screen_standby_align_hook", False),
        (0x0805CC16, bytes.fromhex("032984bf"), "screen_standby_focus_hook", False),
        (0x0802B1B8, bytes.fromhex("d2f8c420"), "screen_standby_click_hook", False),
        (0x0802B280, bytes.fromhex("032c0c54"), "screen_standby_scroll_hook", False),
        (0x080206A4, bytes.fromhex("3878285c"), "screen_standby_unit_hook", False),
        (0x0801E292, branch(0x0801E292, 0x080209F8), "menu_key_hook", False),
    )
    for at, expected, name, link in hooks:
        patch(at, expected, branch(at, symbols[name], link))
    patch(0x0805CB76, bytes.fromhex("6920c5f8c490"),
          branch(0x0805CB76, symbols["screen_standby_build_hook"]) + bytes.fromhex("00bf"))
    patch(0x0802B1C8, bytes.fromhex("30461cf059fb"),
          branch(0x0802B1C8, symbols["screen_standby_click_finish_hook"]) + bytes.fromhex("00bf"))
    patch(0x080164CC, bytes.fromhex("d4f8b400"), bytes.fromhex("d4f83400"))
    patch(0x0803B3D0, bytes.fromhex("24d0"), bytes.fromhex("3be0"))
    patch(0x080159D6, bytes.fromhex("d8f8b400"), bytes.fromhex("d8f83400"))
    patch(0x08030B48, bytes.fromhex("70b5f1f783fc"),
          branch(0x08030B48, symbols["tx_direct_observer_hook"]) + bytes.fromhex("00bf"))
    if selective_radio:
        for at, expected, name, link in (
            (0x080230F8, bytes.fromhex("05494978"), "d5_gate_hook", False),
            (0x08018260, bytes.fromhex("42484349"), "test_local_gate_hook", False),
            (0x08022DBC, bytes.fromhex("0c4b5b78"), "a9_normal_filter_hook", False),
            (0x08022DFC, bytes.fromhex("0c4b5b78"), "a9_fast_filter_hook", False),
            (0x0801FEF8, bytes.fromhex("25714048"), "sr_rollover_guard_hook", False),
            (0x08023A9E, bytes.fromhex("7cf09df8"), "sr_boot_repair_guard_hook", False),
        ):
            patch(at, expected, branch(at, symbols[name], link))
        patch(0x0804B366, bytes.fromhex("4ff6c051"), bytes.fromhex("4ff61051"))
    else:
        patch(0x0804B366, bytes.fromhex("4ff6c051"), bytes.fromhex("4ff63851"))
    patch(0x080A0840, bytes.fromhex("40f22c10"), bytes.fromhex("40f29100"))
    assert image[0xA0000:] == baseline[0xA0000:]
    image[0xE1000:0xE1010] = md5(image[:0xE1000]).digest()
    return bytes(image)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--zig", type=Path, default=ROOT/"compiler/ziglang/zig.exe")
    parser.add_argument("--selective-radio", action="store_true")
    parser.add_argument("--elf-only", action="store_true")
    args = parser.parse_args()
    with ZipFile(args.baseline) as original:
        baseline = original.read(BIN)
    assert sha256(baseline).hexdigest() == BASELINE_SHA
    payloads, symbols = compile_overlay(args.zig.resolve(), baseline, selective_radio=args.selective_radio)
    if args.elf_only:
        for name, start, end in PATCH_RANGES:
            used = len(payloads.get(start, b""))
            cap = end - start
            assert used <= cap, f"{name} overflow: {used} > {cap}"
        text_used = len(payloads[CODE])
        text_free = (APP_END - CODE) - text_used
        print(f"ELF compile OK (selective_radio={int(args.selective_radio)}, .text={text_used}, free={text_free})")
        return
    image = build(baseline, payloads, symbols, selective_radio=args.selective_radio)
    digest = sha256(image).hexdigest()
    print(f"{digest}  {BIN}")
    reclaimed = sum(len(data) for start, data in payloads.items() if start != CODE)
    payload_size = sum(map(len, payloads.values()))
    free = APP_END - CODE - len(payloads[CODE])
    total_free = sum(end - start - len(payloads[start]) for _, start, end in PATCH_RANGES)
    reserved_ram = (0x1000FDC0 - 0x1000FD10) if args.selective_radio else (0x1000FDC0 - 0x1000FD38)
    print(f"{payload_size} overlay flash bytes, {reclaimed} in reused regions, "
          f"{free} contiguous flash bytes free, {total_free} total free, {reserved_ram} reserved RAM bytes")
    if args.output.suffix.lower() == ".bin":
        with args.output.open("xb") as output:
            output.write(image)
        return
    with ZipFile(args.output, "x", ZIP_DEFLATED) as output:
        output.writestr(BIN, image)
        output.writestr("SHA256SUMS.txt", f"{digest}  {BIN}\n")
        for source in (*SOURCES, Path(__file__).name):
            output.write(ROOT/source, source)
        output.write(ROOT/"README.md", "README.md")


if __name__ == "__main__":
    main()
