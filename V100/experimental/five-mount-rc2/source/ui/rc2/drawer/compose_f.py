"""Exercise the shared compose API with published Zoom/Step, writing only here."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/'compose'))
import compose_mounts as compose
from build_drawer import profile, linker, PORT


def build(model):
    with tempfile.TemporaryDirectory() as work:
        image,record=compose.build(Path(work),model)
    name=record['file']
    step=json.loads((HERE.parent/f'step/candidate/{model}.json').read_text())
    assert step['edits']==record['layers']['step']
    parent=(HERE.parent/'gesture/candidate'/name).read_bytes()
    assert compose.step.apply(parent,step['edits'])==(HERE.parent/'step/candidate'/name).read_bytes()
    old=profile(model,linker,PORT)[-1]['sync'][0]
    zoom=(HERE.parent/'zoom/candidate'/name).read_bytes()
    assert image[old:old+4]==zoom[old:old+4]
    out=HERE/'composed'
    out.mkdir(exist_ok=True)
    (out/name).write_bytes(image)
    (out/f'{model}.json').write_text(json.dumps(record,indent=2)+'\n')
    print(model,record['sha256'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--models',default='FCNOS')
    for m in p.parse_args().models: build(m)
