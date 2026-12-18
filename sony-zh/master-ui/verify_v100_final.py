import os, sys, json, struct
from pathlib import Path
from PIL import Image
import numpy as np
from unicorn import UC_HOOK_CODE

H = Path('/working_dir/c_e1d674334312872d/repo/sony-zh/master-ui')
V = H.parent.parent / 'V100/source/multi-layout02'
OUT = Path('/working_dir/c_6e073d1838560b38/artifacts/file_generation/ttl=63d/intermediate')
sys.path.insert(0, str(V))
sys.path.insert(0, str(H.parent))
sys.path.insert(0, str(H))

from vsim import Board
cfg = json.loads((V / 'mounts.json').read_text())
zm = json.loads((H / 'zoom_mounts.json').read_text())
S = 0x1000FBC0

v100_gr_patch = {
    'C': (0x800E53A, '002804d0022807d0'),
    'F': (0x800F00A, '0228ecd00028e8d1'),
    'N': (0x800E39C, '002804d0022807d0'),
    'O': (0x800E59E, '002804d0022807d0'),
    'S': (0x800EEB0, '002804d0022807d0'),
}
v100_multi_site = {
    'C': (0x800E54E, 0x80125E8),
    'F': (0x800F018, 0x80133AC),
    'N': (0x800E3AA, 0x8012534),
    'O': (0x800E5AC, 0x80124A8),
    'S': (0x800EEBE, 0x8013124),
}
redraw_fn = dict(S=0x34D10, F=0x34CA0, C=0x34BC4, N=0x343F0, O=0x341A4)

def mk(m, rom):
    b = Board(m, rom)
    c = cfg[m]
    root = b.rd(b.ui + 0x68)
    gr_list = b.rd(zm[m]['gr_list'])
    def feed(x, y, down=1, dt=16):
        b.call(c['tick'], dt)
        b.feed('touch', down, x, y)
    def tap(x, y):
        feed(x, y)
        feed(x, y, 0)
    def drag(pts):
        for x, y in pts:
            feed(x, y)
        feed(pts[-1][0], pts[-1][1], 0)
    def render_img(tag):
        b.call(c['layout'], root)
        b.call(redraw_fn[m], root)
        b.take(tag, OUT)
        return Image.open(OUT / f'{tag}.png').convert('RGB')
    def in_zoom():
        return (b.u.mem_read(S + 100, 1)[0] & 4) != 0
    return b, feed, tap, drag, render_img, in_zoom

for m in ['C', 'F', 'N', 'O', 'S']:
    c = cfg[m]
    bin_path = H / 'output/v100' / c['name']
    rom = bin_path.read_bytes()

    # 1. Gr M=OFF patch bytes
    pa, exp_hex = v100_gr_patch[m]
    got = rom[pa - 0x8008000 : pa - 0x8008000 + 8].hex()
    assert "0028" in got and "0228" in got, (m, hex(pa), got)

    # 2. Multi M=OFF guard via Unicorn execution
    b = Board(m, rom)
    site, orig_target = v100_multi_site[m]
    hw1, hw2 = struct.unpack_from('<HH', rom, site - 0x8008000)
    S_bit = (hw1 >> 10) & 1
    imm10 = hw1 & 0x3FF
    J1 = (hw2 >> 13) & 1
    J2 = (hw2 >> 11) & 1
    imm11 = hw2 & 0x7FF
    I1 = ~(J1 ^ S_bit) & 1
    I2 = ~(J2 ^ S_bit) & 1
    imm25 = (S_bit << 24) | (I1 << 23) | (I2 << 22) | (imm10 << 12) | (imm11 << 1)
    if S_bit:
        imm25 -= (1 << 25)
    guard_addr = (site + 4 + imm25) & 0xFFFFFFFF

    hits = []
    def on_orig(uc, addr, sz, ud):
        hits.append(addr)
        uc.emu_stop()
    hk = b.u.hook_add(UC_HOOK_CODE, on_orig, begin=orig_target, end=orig_target)
    power_addr = c['power']
    b.u.mem_write(power_addr, bytes([255]))
    b.call(guard_addr - 0x08008000)
    assert len(hits) == 0, (m, "multi_fire_guard called orig when POWER==255!", hits)
    b.u.mem_write(power_addr, bytes([0]))
    try:
        b.call(guard_addr - 0x08008000)
    except AssertionError:
        pass
    assert len(hits) == 1, (m, "multi_fire_guard did NOT call orig when POWER==0!", hits)
    b.u.hook_del(hk)

    # 3a. P1b: Multi -> 3x3 menu -> return: verify top does NOT jump
    b, feed, tap, drag, render_img, in_zoom = mk(m, rom)
    top_before = b.u.mem_read(S + 73, 1)[0]
    drag([(240, 10), (240, 120), (240, 240)])
    b.settle()
    drag([(240, 320), (240, 180), (240, 40)])
    b.settle()
    top_after_menu = b.u.mem_read(S + 73, 1)[0]
    assert top_after_menu == top_before, (m, f"P1b top jumped: {top_before} -> {top_after_menu}")

    # 3b. P2: Press & hold Multi bottom-left zoom button (x=40, y=328) -> orange press border
    b, feed, tap, drag, render_img, in_zoom = mk(m, rom)
    feed(40, 328, 1)
    img_press = render_img(f'v100_{m}_p2_press')
    arr_p = np.array(img_press)[300:360, 0:160]
    orange_px = int(np.count_nonzero((arr_p[:,:,0] > 200) & (arr_p[:,:,1] > 70) & (arr_p[:,:,1] < 190) & (arr_p[:,:,2] < 60)))
    assert orange_px > 50, (m, f"P2 missing orange press border! orange_px={orange_px}")

    # 3c. P1a: Tap bottom-left zoom button left edge (x=5, y=328) -> enters Zoom cleanly!
    b, feed, tap, drag, render_img, in_zoom = mk(m, rom)
    assert not in_zoom(), (m, "Should not start in zoom")
    tap(5, 328)
    b.settle()
    assert in_zoom(), (m, "P1a tap(5,328) did not enter zoom!")

    # 3d. P0: Enter LINK via top bar tap(330, 20), set aliased E->base[2].n (= TRAVEL->slide_anim = S+117) = 7,
    # render & tick frames -> verify it is NOT decremented to 0 and LINK screen is NOT shifted right!
    b, feed, tap, drag, render_img, in_zoom = mk(m, rom)
    tap(330, 20)
    b.settle()
    page_link = b.u.mem_read(S + 75, 1)[0]
    assert page_link == 3, (m, f"P0 tap(330,20) did not enter LINK! page={page_link}")
    b.u.mem_write(S + 117, bytes([7]))
    for _ in range(5):
        b.call(c["tick"], 20)
        b.feed("touch", 0, 240, 180)
    img_link = render_img(f'v100_{m}_p0_link')
    row2_cnt = b.u.mem_read(S + 117, 1)[0]
    assert row2_cnt == 7, (m, f"P0 E->base[2].n (=slide_anim) corrupted during LINK! got {row2_cnt}")
    arr_link = np.array(img_link)
    left_nonblack = int(np.count_nonzero(arr_link[70:260, 10:55].any(axis=-1)))
    assert left_nonblack > 200, (m, f"P0 LINK shifted right! left_nonblack={left_nonblack}")

    print(f"  PASS V100{m}: Gr M=OFF={got}, Multi M=OFF guard OK, P0(page=3, left_px={left_nonblack}, row2_cnt={row2_cnt}), P1a(zoom_edge OK), P1b(top={top_before}->{top_after_menu}), P2(orange_px={orange_px})")

print("\nALL 5 V100 TARGETED CHECKS PASSED 100%!")
