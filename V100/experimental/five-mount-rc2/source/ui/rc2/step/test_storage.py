"""Run the existing native pack/write/cold-scan cap suite without modifying its owner directory."""
import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
PORT=HERE.parents[2]
sys.path[:0]=[str(PORT/'space/power'),str(PORT.parent.parent/'2026-12-08/gen/work/toolchain')]
from verify_cap import exercise


def run(model):
    file,=(HERE/'candidate').glob(f'V100{model}_*.bin')
    result=exercise(model,file.read_bytes())
    folder=HERE/'evidence'/model
    folder.mkdir(parents=True,exist_ok=True)
    (folder/'storage.json').write_text(json.dumps(result,indent=2)+'\n')
    return model,result['sha256']

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models',default='FCNOS')
    args=parser.parse_args()
    with ProcessPoolExecutor(max_workers=5) as pool:
        for model,digest in pool.map(run,args.models):print(model,'PASS',digest,flush=True)
