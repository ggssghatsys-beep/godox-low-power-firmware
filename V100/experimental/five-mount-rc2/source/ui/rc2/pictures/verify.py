"""Exercise native LVGL full-screen flush and compare RGB565 pixels."""
import argparse
import json
from pathlib import Path
import sys

sys.dont_write_bytecode = True
from build_pictures import HERE, PORT, MOUNTS, digest, reference, require, load
sys.path[:0] = [str(PORT.parent.parent/'2026-12-08/gen/work/toolchain'),
                str(PORT/'groups/select-light'), str(PORT/'space')]
from verify_ui import Capture, path
from test_menu import Screen
from unicorn import UC_HOOK_CODE
from unicorn.arm_const import UC_ARM_REG_R1
from space import BASE, image

# Actual 71x71 image objects in the native 480x360 drawer.
ICON_X = (205,357)
TOP = 20


def run_menu(model, data, kind, output):
    ram = load(PORT/'link/page/native.json')[model]['ram']
    screen = Screen(model, data, language=0)
    screen.u.mem_write(ram['role'],bytes([3,1,0,7]))
    screen.u.mem_write(ram['control'],b'\0')
    cap = Capture(screen,data)
    draws = {}
    if kind == 'fixed':
        profile = load(PORT/'space/resource-banks.json')[model]
        slot = profile['hook']['slot']
        addr = int.from_bytes(data[slot+4:slot+8],'little') & ~1
        def line(u,*_):
            descriptor = screen.rd(u.reg_read(UC_ARM_REG_R1)+4)
            draws[descriptor] = draws.get(descriptor,0)+1
        screen.u.hook_add(UC_HOOK_CODE,line,begin=addr,end=addr)
    for number in (5,1):
        screen.call(screen.transition,number,0)
        screen.settle()
    cap.take(f'{kind}-gr',output)
    gr = cap.frames[-1]
    for x in range(10,221,30):
        screen.feed('touch',1,x,40)
    screen.feed('touch',0,x,40)
    screen.settle()
    require(screen.u.mem_read(screen.ui+7,1)==b'\x05','drawer navigation')
    cap.take(f'{kind}-drawer',output)
    if kind=='fixed':
        for r in profile['resources'][:2]:
            require(draws.get(BASE+r['descriptor'],0)>=71,'native menu did not read icon rows')
    return gr,cap.frames[-1],draws


def compare(model, data, output):
    _,base = reference(model)
    original = image(model)
    gr0,original_fb,_ = run_menu(model,original,'reference',output)
    gr1,broken_fb,_ = run_menu(model,base,'rc1',output)
    gr2,fixed_fb,draws = run_menu(model,data,'fixed',output)
    require(gr1 == gr2, 'Gr framebuffer changed')
    residual = bytearray(fixed_fb)
    report = {}
    for name,x in zip(('Sender','Receiver'),ICON_X):
        def crop(frame):
            return b''.join(frame[(y*480+x)*2:(y*480+x+71)*2] for y in range(TOP,TOP+71))
        golden,bad,good = map(crop,(original_fb,broken_fb,fixed_fb))
        n = sum(bad[i:i+2]!=golden[i:i+2] for i in range(0,len(bad),2))
        require(n > 1000, f'{model}/{name}: RC1 failure not reproduced')
        require(golden == good, f'{model}/{name}: different corrected pixels')
        for y in range(TOP,TOP+71):
            at=(480*y+x)*2
            residual[at:at+142]=broken_fb[at:at+142]
        report[name]=dict(rect=[x,TOP,71,71],rc1_wrong_pixels=n,fixed_wrong_pixels=0,rgb565_sha256=digest(good))
    require(residual == broken_fb, 'unexpected changes outside two icons')
    return dict(model=model,reference_sha256=digest(original),rc1_sha256=digest(base),candidate_sha256=digest(data),
                gr_rgb565=digest(gr2),drawer_rgb565=digest(fixed_fb),icons=report,outside_icon_diffs=0,
                read_line_calls={hex(k):v for k,v in draws.items()})


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--model',choices=MOUNTS)
    args=parser.parse_args()
    for model in args.model or MOUNTS:
        out=HERE/'evidence'/model
        out.mkdir(parents=True,exist_ok=True)
        source,_=reference(model)
        result=compare(model,(HERE/'candidate'/source.name).read_bytes(),out)
        (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
        print(json.dumps(result),flush=True)
