"""从公开 R42 通用版复现 R44，拒绝未知输入和不匹配的输出。"""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2] / 'sony-zh'))
from elf import branch, contents

# R42 公共镜像的 M4 映射和七个底座之后的校验字段。
BASE = 0x0800C000
M4_SIZE = 0xA0000
CHECK = 0xE1000
# R42 造型灯界面的调用位置。普通版最后一处为尾跳转。
IDS=[
 {0x808b32a:'normal_local',0x808b3aa:'normal_local',0x808b4c0:'normal_local',
  0x808b83c:'normal_local',0x808fa80:'normal_local'},
 {0x807af24:'round_local',0x80a7baa:'round_local',0x80a7ea8:'round_local',
  0x80a83d8:'round_local',0x80a9130:'round_toggle',0x807b384:'round_home'}]
TAIL = 0x808fa80
# 文件名、R42/R44 发行摘要、原开关判断地址、链接段入口。
MODELS = [
    ('iT32_V1.18.bin',
     '7f6672a1cfa42cf86b8162e8e80158dd43e6243e2f35bcfc111a5ed4e427ee4b',
     'a3a11d4420dc174449e974651901d464ef3d9f5d8afbb8ac32d3b6eae949af6e',
     0x08020b72, 'normal', ('normal_draw', 'normal_row')),
    ('iT32R_V1.02.bin',
     '5a2b05a119722c290c17956036381c2ab719e6d5e57ebfd1becfda4abc13fb76',
     'd466e080a6728b3c8ef658bdc8fe026adec1b1614469ec64817cb60301dc2faf',
     0x08020bde, 'round', ('round_toggle',)),
]


def assemble(name, temp):
    obj = temp / (name + '.o')
    elf = obj.with_suffix('.elf')
    subprocess.run(['clang', '--target=arm-none-eabi', '-mcpu=cortex-m4',
                    '-mthumb', '-c', HERE / (name + '.S'), '-o', obj], check=True)
    subprocess.run(['ld.lld', '-T', HERE / (name + '.ld'), '-o', elf, obj], check=True)
    return contents(elf)


def build(src, dest):
    with tempfile.TemporaryDirectory() as tmp:
        model, symbols = assemble('model', Path(tmp))
        sleep, entries = assemble('sleep', Path(tmp))
    images = {}
    for i, (name, orig, final, site, target, sections) in enumerate(MODELS):
        image = bytearray((src / name).read_bytes())
        if hashlib.sha256(image).hexdigest() != orig:
            raise ValueError('需要原始 R42 通用版 ' + name)
        patches = {symbols[k]: model[symbols[k]] for k in sections}
        for pc, label in IDS[i].items():
            patches[pc] = branch(pc, symbols[label], pc != TAIL)
        entry = entries[target]
        patches[site] = branch(site, entry)
        patches[entry] = sleep[entry]
        for pc, code in patches.items():
            offset = pc - BASE
            if not 0 <= offset <= M4_SIZE - len(code):
                raise ValueError(hex(pc))
            image[offset:offset+len(code)] = code
        digest = hashlib.md5(image[:CHECK]).digest()
        image[CHECK:CHECK+len(digest)] = digest
        if hashlib.sha256(image).hexdigest() != final:
            raise ValueError('输出与 R44 发行文件不一致 ' + name)
        images[name] = image
    dest.mkdir(parents=True, exist_ok=False)
    for name, image in images.items():
        (dest / name).write_bytes(image)
        print(hashlib.sha256(image).hexdigest(), name)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('src', type=Path)
    parser.add_argument('dest', type=Path)
    args = parser.parse_args()
    build(args.src, args.dest)
