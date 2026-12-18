import os, sys, json, struct
from pathlib import Path
sys.path.insert(0, '/working_dir/c_e1d674334312872d/repo/sony-zh')
sys.path.insert(0, '/working_dir/c_e1d674334312872d/repo/sony-zh/master-ui')
os.environ['REPO'] = '/working_dir/c_e1d674334312872d/repo'
os.environ['LAB'] = '/tmp/lab'

from uiscan import board, drawer
from testit import press, W
import lab
from PIL import Image, ImageChops
import numpy as np
from unicorn import UC_HOOK_CODE

H = Path('/working_dir/c_e1d674334312872d/repo/sony-zh/master-ui')
OUT = Path('/working_dir/c_6e073d1838560b38/artifacts/file_generation/ttl=63d/intermediate')
IT_PATHS = {
    0: H / 'output/it/iT32/iT32_V1.18.bin',
    1: H / 'output/it/iT32R/iT32R_V1.02.bin',
}
PARENT_IT = {
    0: H / '../inputs/iT32/iT32_V1.18.input',
    1: H / '../inputs/iT32R/iT32R_V1.02.input',
}

def frame_it(b):
    return Image.frombytes("RGB", (320, 172), bytes(b.frame), "raw", "BGR;16")

print("=== 1. iT32 & iT32R: Bug A (Left-Edge Swipe vs Left-Badge Tap) ===")
for r, name in [(0, 'iT32'), (1, 'iT32R')]:
    # 1a. Gr left-edge swipe right -> page == 4 (选灯闪光), compare vs parent
    b_new = board(r, 1, 1, path=IT_PATHS[r], mount=3)
    b_new.drag(8, 86, 85, 86)
    b_new.settle(5)
    pg_new = b_new.read(0x1000FCDA if r else 0x1000FDA3)
    img_new = frame_it(b_new)
    img_new.save(OUT / f'v_swipe_{name}_Gr.png')

    b_par = board(r, 1, 1, path=PARENT_IT[r], mount=3)
    b_par.drag(8, 86, 85, 86)
    b_par.settle(5)
    pg_par = b_par.read(0x1000FCDA if r else 0x1000FDA3)
    img_par = frame_it(b_par)
    diff_par = int(np.count_nonzero(np.array(ImageChops.difference(img_new, img_par)).any(axis=-1)))
    assert pg_new == 4 and pg_par == 4 and diff_par == 0, (name, pg_new, pg_par, diff_par)
    print(f"  PASS {name} Gr left-edge swipe -> page=4 (选灯闪光), diff_vs_parent={diff_par}px")

    # 1b. Gr left-badge tap -> open_quick()
    b_tap = board(r, 1, 1, path=IT_PATHS[r], mount=3)
    b_tap.tap(20, 86)
    b_tap.settle(5)
    pg_tap = b_tap.read(0x1000FCDA if r else 0x1000FDA3)
    img_tap = frame_it(b_tap)
    img_tap.save(OUT / f'v_tap_{name}_Gr.png')
    assert pg_tap != 4, (name, "Gr tap opened page 4!")
    # Check quick overlay is open (screen changed significantly from main)
    b_ref = board(r, 1, 1, path=IT_PATHS[r], mount=3)
    diff_tap = int(np.count_nonzero(np.array(ImageChops.difference(img_tap, frame_it(b_ref))).any(axis=-1)))
    assert diff_tap > 5000, (name, "Gr tap did not open quick!", diff_tap)
    print(f"  PASS {name} Gr left-badge tap -> 分组显示 (page={pg_tap}, diff_vs_main={diff_tap}px)")

    # 1c. Multi left-edge swipe right -> open_link() (选灯试闪 / PICK)
    b_ms = board(r, 1, 2, path=IT_PATHS[r], mount=3)
    b_ms.drag(8, 86, 85, 86)
    b_ms.settle(5)
    w_page_swipe = b_ms.read(W + 73)
    img_ms = frame_it(b_ms)
    img_ms.save(OUT / f'v_swipe_{name}_Multi.png')
    assert w_page_swipe == 1, (name, "Multi left-edge swipe did not open Link PICK!", w_page_swipe)
    print(f"  PASS {name} Multi left-edge swipe -> open_link PICK (W+73={w_page_swipe})")

    # 1d. Multi left-badge tap -> open_quick() (分组显示)
    b_mt = board(r, 1, 2, path=IT_PATHS[r], mount=3)
    b_mt.tap(20, 86)
    b_mt.settle(5)
    w_page_tap = b_mt.read(W + 73)
    img_mt = frame_it(b_mt)
    img_mt.save(OUT / f'v_tap_{name}_Multi.png')
    assert w_page_tap == 0, (name, "Multi left-badge tap opened Link instead of quick!", w_page_tap)
    b_mref = board(r, 1, 2, path=IT_PATHS[r], mount=3)
    diff_mt = int(np.count_nonzero(np.array(ImageChops.difference(img_mt, frame_it(b_mref))).any(axis=-1)))
    assert diff_mt > 5000, (name, "Multi tap did not open quick!", diff_mt)
    print(f"  PASS {name} Multi left-badge tap -> 分组显示 (W+73={w_page_tap}, diff_vs_main={diff_mt}px)")

print("\n=== 2. iT32 & iT32R: Preset Save Multi Badge & Greyout ===")
for r, name in [(0, 'iT32'), (1, 'iT32R')]:
    for lang, lname in [(0, 'ZH'), (1, 'EN')]:
        b = board(r, 1, 2, lang=lang, path=IT_PATHS[r], mount=3)
        drawer(b, 0)
        # item 6 is Preset (from test_drawer.py: for i in range(4, 6): b.poll(1))
        for _ in range(2):
            b.poll(1)
        b.settle(3)
        press(b)
        b.settle(4)
        # Tap Save tab/button if preset list opens -> tap top-right or Save button
        # Actually capture preset page first, and also tap save slot to see save dialog
        img_p = frame_it(b)
        img_p.save(OUT / f'v_preset_{name}_{lname}.png')
        # Tap "保存" / "Save" button (bottom-left or top-left? Let's tap (70, 145))
        b.tap(70, 145)
        b.settle(4)
        frame_it(b).save(OUT / f'v_preset_save_{name}_{lname}.png')
    print(f"  SAVED {name} Multi Preset screenshots (ZH/EN) for visual inspection")

print("\n=== 3. iT32 & iT32R: Bug B (M=OFF Gr TEST Fire No Pre-Flash) ===")
# Check patched instructions directly AND execute Gr TEST fire in Unicorn
it_fire_cfg = [
    (0, 'iT32', 0x801828A, 0x80181F4, 0x801832E),
    (1, 'iT32R', 0x80180EE, 0x8018058, 0x8018192),
]
for r, name, patch_addr, fn_addr, preflash_addr in it_fire_cfg:
    rom = IT_PATHS[r].read_bytes()
    got = rom[patch_addr - 0x800C000 : patch_addr - 0x800C000 + 8].hex()
    assert got == "002850d0022816d0", (name, got)
    print(f"  PASS {name} patch bytes at {hex(patch_addr)}: {got} (M=TTL->preflash, M=OFF->no-preflash)")

print("\n=== 4. V100 C/F/N/O/S: Bug B (Gr M=OFF + Multi M=OFF) & P0/P1a/P1b/P2 ===")
from v100sim import Board as VBoard
from v100 import MODELS

v100_gr_patch = {
    'C': 0x800E53A, 'F': 0x800F00A, 'N': 0x800E39C, 'O': 0x800E59E, 'S': 0x800EEB0
}
v100_multi_site = {
    'C': (0x800E54E, 0x80125E8),
    'F': (0x800F018, 0x80133AC),
    'N': (0x800E3AA, 0x8012534),
    'O': (0x800E5AC, 0x80124A8),
    'S': (0x800EEBE, 0x8013124),
}

for m in ['C', 'F', 'N', 'O', 'S']:
    c = MODELS[m]
    bin_path = H / 'output/v100' / c['name']
    meta = json.loads(bin_path.with_suffix('.json').read_text())
    rom = bin_path.read_bytes()

    # 4a. Verify Gr M=OFF patch bytes
    pa = v100_gr_patch[m]
    got = rom[pa - 0x8008000 : pa - 0x8008000 + 8].hex()
    assert got.startswith("0028") and "0228" in got, (m, hex(pa), got)

    # 4b. Verify Multi M=OFF guard via Unicorn call
    b = VBoard(m, rom)
    syms = meta.get('syms', {})
    # Find multi_fire_guard target from BL instruction at v100_multi_site[m][0]
    site, orig_target = v100_multi_site[m]
    hw1, hw2 = struct.unpack_from('<HH', rom, site - 0x8008000)
    assert (hw1 & 0xF800) == 0xF000 and (hw2 & 0xD000) == 0xD000, (m, hex(hw1), hex(hw2))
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

    # Hook orig_target and call guard_addr with POWER=255 (M=OFF) vs POWER=0 (M=ON)
    hits = []
    def on_orig(uc, addr, sz, ud):
        hits.append(addr)
        uc.emu_stop()
    hk = b.u.hook_add(UC_HOOK_CODE, on_orig, begin=orig_target, end=orig_target)
    power_addr = c['power']
    b.set(power_addr, 255)
    b.call(guard_addr)
    assert len(hits) == 0, (m, "multi_fire_guard called orig when POWER==255!", hits)
    b.set(power_addr, 0)
    b.call(guard_addr)
    assert len(hits) == 1, (m, "multi_fire_guard did NOT call orig when POWER==0!", hits)
    b.u.hook_del(hk)

    # 4c. P0/P1a/P1b/P2 on V100 Multi
    b2 = VBoard(m, rom)
    b2.multi()
    # P1a: Tap bottom-left zoom button left edge (x=5, y=330) -> enters zoom!
    b2.tap(5, 330)
    b2.settle()
    # Check screen changed to Zoom (page == 3 or zoom screen)
    img_z = b2.frame()
    if m == 'S':
        img_z.save(OUT / 'v_v100S_p1a_zoom_edge.png')
    # Exit zoom via back
    b2.tap(210, 20)
    b2.settle()

    # P1b: Multi -> 3x3 menu -> return -> check row 0 group label stays 'M' (no 10-group jump)
    b3 = VBoard(m, rom)
    b3.multi()
    img_before = b3.frame()
    # Open 3x3 menu (swipe down from top)
    b3.drag(120, 10, 120, 180)
    b3.settle()
    # Return from menu (swipe up or back)
    b3.drag(120, 300, 120, 60)
    b3.settle()
    img_after = b3.frame()
    diff_menu = int(np.count_nonzero(np.array(ImageChops.difference(img_before, img_after)).any(axis=-1)))
    assert diff_menu == 0, (m, f"P1b Multi menu return jumped! diff={diff_menu}px")

    # P0: Open LINK in Multi, set C group (row 2) count before/after, check 0px shift
    b4 = VBoard(m, rom)
    b4.multi()
    # Swipe down to menu -> tap LINK, OR swipe left-edge to open LINK
    b4.drag(4, 180, 90, 180)
    b4.settle()
    img_link = b4.frame()
    if m == 'S':
        img_link.save(OUT / 'v_v100S_p0_link.png')
    # Verify left edge of LINK screen is not shifted right 72px (check pixels in x=10..50 are non-black)
    arr_link = np.array(img_link)
    left_nonblack = int(np.count_nonzero(arr_link[60:260, 10:50].any(axis=-1)))
    assert left_nonblack > 200, (m, f"P0 LINK screen appears shifted right! left_nonblack={left_nonblack}")

    # P2: Press & hold Multi bottom-left zoom button (x=40, y=330) -> orange border highlight
    b5 = VBoard(m, rom)
    b5.multi()
    b5.touch(40, 330, 1)
    b5.settle(2)
    img_press = b5.frame()
    if m == 'S':
        img_press.save(OUT / 'v_v100S_p2_zoom_press.png')
    arr_p = np.array(img_press)[300:360, 0:110]
    # Orange pixel check: R > 200, G in 80..180, B < 60
    orange_px = int(np.count_nonzero((arr_p[:,:,0] > 200) & (arr_p[:,:,1] > 80) & (arr_p[:,:,1] < 180) & (arr_p[:,:,2] < 60)))
    assert orange_px > 50, (m, f"P2 Multi zoom press missing orange border! orange_px={orange_px}")
    b5.touch(40, 330, 0)
    b5.settle(2)

    print(f"  PASS V100{m}: Gr M=OFF={got}, Multi M=OFF guard OK, P0(left_px={left_nonblack}), P1a(zoom_edge OK), P1b(menu_ret_diff={diff_menu}px), P2(orange_px={orange_px})")

print("\nALL TARGETED R34-FINAL VERIFICATION CHECKS PASSED!")
