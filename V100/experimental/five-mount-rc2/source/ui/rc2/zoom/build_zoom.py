"""Stage Zoom into a private copy of the gesture build and compose the picture layer."""
import argparse
import difflib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
GESTURE = HERE.parent/'gesture'
PORT = HERE.parents[2]
sys.path[:0] = [str(PORT.parent.parent/'2026-12-08/gen/work/toolchain'), str(GESTURE), str(HERE.parent/'pictures')]
import build_candidate as gesture
from build_pictures import layer
from build_ui import BASE, DIS, SITES, u32


def native_header(model, image):
    z = SITES[model][2]
    def operand(at, mnemonic):
        i = next(DIS.disasm(image[z+at:z+at+4], BASE+z+at))
        assert i.mnemonic == mnemonic and i.op_str.startswith('r0, ')
        return ((z+at+4)&~3) + int(i.op_str.split('#')[1].strip(']'), 0)
    symbol = operand(0xda,'adr')
    font = u32(image,operand(0xe6,'ldr'))
    assert image[symbol:symbol+4] == '\ue692\0'.encode() and BASE < font < BASE+len(image)
    return f'#define ZOOM_ICON_FONT ((const void*){font:#x})\n#define ZOOM_BACK ((const char*){BASE+symbol:#x})\n'


def build(model, work):
    # Use the upstream packing algorithm and claims; only the staged menu patch differs.
    stage = work/'src'
    stage.mkdir()
    for path in [*GESTURE.glob('*.c'), *GESTURE.glob('*.h')]:
        shutil.copyfile(path, stage/path.name)
    shutil.copytree(GESTURE/'firmware', stage/'firmware')
    menu = work/'menu.c'
    original = (gesture.GROUP/'menu.c').read_text()
    menu.write_text(original)
    for patch in (stage/'firmware/menu.patch', HERE/'menu.patch'):
        subprocess.run(['patch','-s','-F','0',menu,'-i',patch],check=True,cwd=work)
    (stage/'firmware/menu.patch').write_text(''.join(difflib.unified_diff(original.splitlines(True),menu.read_text().splitlines(True),'original','candidate')))
    shutil.copyfile(HERE/'zoom_rows.inc', stage/'zoom_rows.inc')
    name = gesture.load(gesture.GROUP/'candidate/manifest.json')[model]['file']
    base = (gesture.RC1/name).read_bytes()
    header = native_header(model,base)
    (stage/'zoom_native.h').write_text(header)
    obj = work/'obj'
    obj.mkdir()
    gesture.HERE = stage
    try:
        binary, rec = gesture.build(model,obj)
    finally:
        gesture.HERE = GESTURE
    baseline = work/'gesture-baseline'
    baseline.mkdir()
    reference, reference_rec = gesture.build(model,baseline)
    published = (GESTURE/'candidate'/name).read_bytes()
    # The binary adapter is optional when gesture sources are ahead of publication.
    binary_parent = reference_rec['sha256'] if reference == published else None
    image, pictures = layer(model,bytes(binary))
    rec.update(gesture_input_sha256=binary_parent,gesture_zoom_sha256=rec['sha256'],sha256=gesture.digest(image),pictures=pictures,native=header,
               gesture_sources={str(p.relative_to(GESTURE)):gesture.digest(p.read_bytes()) for p in
                                [GESTURE/'build_candidate.py',*GESTURE.glob('*.c'),*GESTURE.glob('*.h'),*(GESTURE/'firmware').glob('*')] if p.is_file()})
    return image, rec

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',default='FCNOS')
    args=p.parse_args()
    out=HERE/'candidate'
    out.mkdir(exist_ok=True)
    for model in args.models:
        with tempfile.TemporaryDirectory(dir=HERE) as tmp:
            image,rec=build(model,Path(tmp))
        (out/rec['file']).write_bytes(image)
        (out/f'{model}.json').write_text(json.dumps(rec,indent=2)+'\n')
        print(model,rec['sha256'],flush=True)
    records=[gesture.load(f) for f in sorted(out.glob('?.json'))]
    (out/'SHA256SUMS.txt').write_text(''.join(f"{r['sha256']}  {r['file']}\n" for r in records))
