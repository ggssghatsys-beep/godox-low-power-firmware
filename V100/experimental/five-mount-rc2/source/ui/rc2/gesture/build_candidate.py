"""Build the isolated horizontal gesture layer against the pinned ordinary RC1."""
import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORT = HERE.parents[2]
GROUP = PORT / 'groups/ui'
SYNC = PORT / 'link/page'
RC1 = PORT / 'integration/ordinary-rc1'
sys.path.insert(0, str(GROUP))
from build_ui import BASE, WORK, branch, elf, mapping


def load(path):
    return json.loads(path.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def build(model, tmp):
    group = load(GROUP/'candidate/manifest.json')[model]
    sync = load(SYNC/'candidate'/f'{model}.json')
    original = (RC1/group['file']).read_bytes()
    assert f"{digest(original)}  {group['file']}" in (RC1/'SHA256SUMS.txt').read_text().splitlines()
    known = {}
    for edit in group['edits'] + sync['edits']:
        start = int(edit['offset'], 0)
        contents = bytes.fromhex(edit['after'])
        assert original[start:start+len(contents)] == contents
        known[edit['name']] = (start, start+len(contents))
    claims = load(PORT/'space/reservations.json')['reservations'][model]
    banks = load(PORT/'space/resource-banks.json')[model]
    profile = load(SYNC/'native.json')[model]
    # Use only a verified historical payload and/or the immediately following FF run.
    regions = []
    for claim in claims:
        owner = claim['owner']
        if owner not in ('groups-presets', 'groups-ui', 'sync-native-page'):
            continue
        start = known['payload_0'][0] if owner == 'groups-presets' else claim['start']
        end = next((b for k,(a,b) in known.items() if a == start and
                    (k.startswith('payload_') or k=='sync_page')), start)
        while end < claim['end'] and original[end] == 255:
            end += 1
        if end > start:
            regions.append((start,end,owner))
    pinned = known['sync_page'][0]
    regions.sort(key=lambda row: (row[0]!=pinned,row[0]))
    assert regions[0][0] == pinned
    j,r,_,fns,const = mapping(model)
    symbols = {**{k:v|1 for k,v in fns.items()}, **const}
    natives = dict(profile['native'],cap=banks['resources'][0]['start']+6144,
                   link_session_action=banks['resources'][0]['start']+4)
    for key, off in natives.items():
        symbols['sync_'+key] = BASE+off+1
    defines = dict(profile['ram'],ngroup=16+(model!='C'))
    (tmp/'model.h').write_text(''.join(f'#define {k.upper()} {v}u\n' for k,v in defines.items()))
    def run(*cmd):
        subprocess.run(cmd, check=True, cwd=tmp, env=dict(os.environ,TMPDIR=str(tmp),
                       ZIG_LOCAL_CACHE_DIR=str(tmp/'lc'), ZIG_GLOBAL_CACHE_DIR=str(tmp/'gc')))
    for name, src in [('menu',GROUP/'menu.c'),('sync',SYNC/'page.c')]:
        shutil.copyfile(src,tmp/f'{name}.c')
        run('patch','-s','-F','0',f'{name}.c','-i',HERE/'firmware'/f'{name}.patch')
    blocks = []
    objs = []
    for src in [tmp/'menu.c',GROUP/'edge.S',tmp/'sync.c',SYNC/'entry.S',HERE/'route.c',HERE/'v100_lvgl.c']:
        flags = [f'-D{k}=sync_{k}' for k in natives] if src.stem in ('sync','entry') else []
        obj = src.stem+'.o'
        objs.append(obj)
        run('clang','-target','thumbv7em-none-eabi','-mcpu=cortex-m4','-mthumb','-Oz','-ffreestanding',
            '-fno-builtin','-fno-unwind-tables','-ffunction-sections','-fdata-sections','-Wall','-Werror',
            '-I',tmp,'-I',GROUP,'-I',SYNC,'-I',HERE,'-I',HERE/'firmware',*flags,'-c',src,'-o',obj)
        for k,(sh,data) in elf((tmp/obj).read_bytes())[0].items():
            if sh[2]&2 and sh[5] and not k.startswith('.ARM.exidx'):
                blocks.append((k!='.entry',-sh[5],max(1,sh[8]),obj,k))
    used = [0]*len(regions)
    members = [[] for _ in regions]
    for _, negsize, align, obj, k in sorted(blocks):
        for i,(start,end,_) in enumerate(regions):
            stop = ((start+used[i]+align-1)&-align)-negsize
            if stop <= end:
                used[i] = stop-start
                members[i].append(f'{obj}({k})')
                break
        else:
            raise ValueError((model,'capacity',obj,k,used,regions))
    script = [f'{k} = {v};' for k,v in symbols.items()] + ['SECTIONS {']
    for i,(start,_,_) in sorted(enumerate(regions),key=lambda pair: pair[1]):
        script.append(f'.p{i} {BASE+start} : {{ '+ ' '.join(members[i])+' }')
    script.append('/DISCARD/ : { *(.ARM.exidx*) *(.comment) *(.ARM.attributes) } }')
    (tmp/'layout.ld').write_text('\n'.join(script))
    run(WORK/'toolchain/ziglang/zig','ld.lld','-T','layout.ld','-e','gr_hook',*objs,'-o','out.elf')
    sections, syms = elf((tmp/'out.elf').read_bytes())
    assert syms['entries']==BASE+pinned+1
    edits = []
    result = bytearray(original)
    def put(owner,start,data):
        end = start+len(data)
        assert result[start:end] == original[start:end]
        edits.append(dict(owner=owner,offset=hex(start),end_exclusive=hex(end),
                          before=original[start:end].hex(),after=data.hex()))
        result[start:end] = data
    for k,(sh,data) in sections.items():
        if sh[2]&2 and sh[5]:
            assert k.startswith('.p') and sh[1]==1
            start,end,owner = regions[int(k[2:])]
            assert sh[3]==BASE+start and len(data)<=end-start
            put(owner,start,data)
    for name,off,fn in [('drawer_register',j+0x6d8,'register_tile'),('drawer_ready',j+0x6f8,'drawer_ready'),('gr_edge',r,'gr_hook')]:
        assert known[name]==(off,off+4)
        put(name,off,branch(off,(syms[fn]&~1)-BASE,True))
    reserve = load(HERE/'firmware/picture-reserve.json')[model]
    slot = banks['hook']['slot']
    for a,b in [(int(reserve['file_start'],0),int(reserve['file_end_exclusive'],0)),(slot,slot+8)]:
        assert result[a:b]==original[a:b]
        assert all(int(e['offset'],0)>=b or int(e['end_exclusive'],0)<=a for e in edits)
    record = dict(model=model,file=group['file'],base_sha256=digest(original),sha256=digest(result),
                  picture_reserve=reserve,decoder_slot=hex(slot),edits=edits)
    return result, record


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',default='FCNOS')
    parser.add_argument('--out',type=Path,default=HERE/'candidate')
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    for m in args.models:
        with tempfile.TemporaryDirectory() as name:
            data, rec=build(m,Path(name))
        (args.out/rec['file']).write_bytes(data)
        (args.out/f'{m}.json').write_text(json.dumps(rec,indent=2)+'\n')
        print(m,rec['sha256'],flush=True)

if __name__=='__main__':
    main()
