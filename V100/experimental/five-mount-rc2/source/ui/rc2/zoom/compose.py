"""Upgrade a matching gesture ROM, preserving the default pictures layer if present."""
import argparse
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def digest(data):
    return hashlib.sha256(data).hexdigest()


def edits(data, records, reverse=False):
    result=bytearray(data)
    for r in records:
        start=int(r['offset'],0) if 'offset' in r else r['start']
        before,after=(bytes.fromhex(r[k]) for k in ('before','after'))
        if reverse:
            before,after=after,before
        if len(before)!=len(after) or result[start:start+len(before)]!=before:
            raise ValueError(f'preimage mismatch at {start:#x}')
        result[start:start+len(before)]=after
    return bytes(result)


def compose(m, data):
    rec=json.loads((HERE/'candidate'/f'{m}.json').read_text())
    gesture=json.loads((HERE.parent/'gesture/candidate'/f'{m}.json').read_text())
    if gesture['base_sha256'] != rec['base_sha256'] or gesture['sha256'] != rec['gesture_input_sha256']:
        raise ValueError('gesture revision changed; rebuild from source')
    pictures=rec['pictures']['edits']
    with_pictures=digest(data)!=gesture['sha256']
    if with_pictures:
        data=edits(data,pictures,True)
    if digest(data)!=gesture['sha256']:
        raise ValueError('unrecognized gesture input')
    base=edits(data,gesture['edits'],True)
    if digest(base)!=rec['base_sha256']:
        raise ValueError('ordinary RC1 digest mismatch')
    result=edits(base,rec['edits'])
    if with_pictures:
        result=edits(result,pictures)
    expected=rec['sha256'] if with_pictures else rec['gesture_zoom_sha256']
    if digest(result)!=expected:
        raise ValueError('output digest mismatch')
    return result

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir',type=Path,default=HERE.parent/'gesture/candidate')
    parser.add_argument('--models',default='FCNOS')
    args=parser.parse_args()
    out=HERE/'composed'
    out.mkdir(exist_ok=True)
    for m in args.models:
        name=json.loads((HERE/'candidate'/f'{m}.json').read_text())['file']
        result=compose(m,(args.input_dir/name).read_bytes())
        (out/name).write_bytes(result)
        print(m,digest(result))
