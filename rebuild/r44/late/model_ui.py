"""仅对已验过的 iT32 / iT32R 自有界面增量取消亮度输入接管。无文件写入。

apply_ui(data, profile) 只返回未封装的 bytes。允许和本轮互斥改动组合，
须在整件原始输入上先调用。外层统一更新容器、验收、交付。
"""
from hashlib import sha256, md5
from pathlib import Path
from runpy import run_path

# sony-zh/master-ui/toolchain.py::Image 与 finish 的地址、容器、主控边界。
BASE, LIMIT, CHECK = 0x0800C000, 0xA0000, 0xE1000
SONY = Path(__file__).resolve().parent
# 同仓 225106b 的 Thumb 工具。使用原 short_branch 编码及 branch 反验调用者。
ELF_SHA = '2dc6cadff105b9d874f387ae9b645b8248635caa78fd75f8662079750d43115f'
# 双件源自 master-ui/expected.json。
PINS = {
    'iT32-R40': '6c93fca2dcccdf41ba5b72a5316d47e380a1dbf7d0ff4ed1c16a6fffb00c35df',
    'iT32R-R40': 'b28a9e5521e21b5090ff2cf8e08d8cba3b16e1ed775555fd4434980a010ea960',
}
# 前像来自对应整件。首地址、完整判断和落点窗口、被替换半字的偏移、现有落点偏移。
# R40 的 local_ml_active 返回假，触摸和拨轮均走后续流程。
WINDOWS = {
    'iT32-R40': (
        (0x0809A3FC, '40f6e330c2f2000000780b280ad14ff6e840c1f20000007820b97146'
                     'd4f735fa8e4601d000207047ddf711ba', 12, 36),),
    'iT32R-R40': (
        (0x0808680C, '40f6e730c2f2000000780b280ad14ff6da40c1f20000007820b97146'
                     '0bf05df98e4601d000207047fff716be', 12, 36),),

}
# sony-zh/build/it/manifest.json 中原有 liveTouch/liveEncoder 挂点与整件实际跳向。
# R40 多查两处内部对 local_ml_active 的直接调用。
CALLS = {
    'iT32-R40': ((0x080AB10C, 0x08091768, True), (0x0803B670, 0x08079AE4, False),
                 (0x080917A2, 0x0809A3FC, True), (0x08079B22, 0x0809A3FC, True)),
    'iT32R-R40': ((0x080979C0, 0x0806E260, True), (0x0803B628, 0x0808BEB8, False),
                  (0x0806E29C, 0x0808680C, True), (0x0808BEF6, 0x0808680C, True)),
}


def _check(condition, message):
    if not condition:
        raise ValueError(message)


def ui_edits(data, profile, *, sony=SONY):
    """按已核实机型名和整件摘要返回 (文件偏移, 原半字, 新半字) 元组。"""
    _check(isinstance(data, bytes) and profile in PINS, '须指定支持的机型版本并传入原始整件 bytes')
    _check(sha256(data).hexdigest() == PINS[profile], f'{profile} 整件摘要不符')
    _check(md5(data[:CHECK]).digest() == data[CHECK:CHECK+16], '原容器校验不符')
    elf = Path(sony) / 'elf.py'
    _check(sha256(elf.read_bytes()).hexdigest() == ELF_SHA, 'Thumb 辅助模块版本不符')
    tools = run_path(str(elf))

    def verify(address, expected):
        at = address - BASE
        _check(0 <= at and not (at & 1) and at + len(expected) <= LIMIT, '超出已核主控区或未对齐')
        _check(data[at:at+len(expected)] == expected, f'{profile} 前像不符 {address:#010x}')

    for addr, target, link in CALLS[profile]:
        verify(addr, tools['branch'](addr, target, link))
    edits = []
    for start, window, site, dest in WINDOWS[profile]:
        code = bytes.fromhex(window)
        verify(start, code)
        _check(0 <= site < dest <= len(code)-2 and not ((site | dest) & 1), '跳转窗口不符')
        pc = start + site
        before = code[site:site+2]
        after = tools['short_branch'](pc, start + dest)
        # 本批短前向跳转原目标不变，仅将自有亮度输入的 BNE 改成同目标的 B。
        _check(before[1] == 0xd1 and after[1] == 0xe0 and before[0] == after[0], '非同目标原有分支')
        _check(not edits or edits[-1][0] != pc-BASE, '重复变更')
        edits.append((pc-BASE, before, after))
    return tuple(edits)


def apply_ui(data, profile, *, sony=SONY):
    """不修改输入。返回尚未重封校验的中间字节，禁止作为交付件。"""
    edits = ui_edits(data, profile, sony=sony)
    out = bytearray(data)
    for at, before, after in edits:
        _check(out[at:at+2] == before, '前像重叠')
        out[at:at+2] = after
    return bytes(out)
