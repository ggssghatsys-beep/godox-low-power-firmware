"""Index five verified ROMs and pack their exact bytes with SHA256SUMS.txt."""
import hashlib
import json
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

HERE = Path(__file__).resolve().parent
OUT = HERE/'candidate'
MODELS = 'CFNOS'


def load(path):
    return json.loads(path.read_text())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check():
    if not __debug__:
        raise RuntimeError('run without -O')
    index = {}
    members = {}
    for model in MODELS:
        r = load(OUT/f'{model}.json')
        data = (OUT/r['file']).read_bytes()
        report = load(HERE/'evidence'/model/'results.json')
        assert r['model']==report['model']==model
        assert digest(data)==r['sha256']==report['sha256']
        assert sorted(row['language'] for row in report['step'])==[0,1]
        for row in report['step']:
            assert row['sha256']==r['sha256'] and row['model']==model
            frame = row['frame']
            assert digest((HERE/'evidence/step'/model/frame['file']).read_bytes())==frame['png_sha256']
        for frame in report['frames'].values():
            assert digest((HERE/'evidence'/model/frame['file']).read_bytes())==frame['png_sha256']
        original = HERE.parents[2]/'integration/ordinary-rc1'/r['file']
        assert r['rc1_sha256']==digest(original.read_bytes()) and len(data)==original.stat().st_size
        members[r['file']] = data
        index[model] = dict(file=r['file'], bytes=len(data), sha256=r['sha256'],
                            rc1_sha256=r['rc1_sha256'], sync_hook=r['hooks']['sync_role_availability']['pc'],
                            report=f'evidence/{model}/results.json', passed=report['passed'])
    checksums = ''.join(f"{v['sha256']}  {v['file']}\n" for v in index.values())
    members['SHA256SUMS.txt'] = checksums.encode()
    with tempfile.TemporaryDirectory(dir=HERE) as name:
        tmp = Path(name)
        archive = tmp/'V100-RC2-CFNOS.zip'
        with ZipFile(archive,'w') as bundle:
            for filename, data in members.items():
                bundle.writestr(ZipInfo(filename),data,compress_type=ZIP_DEFLATED)
        with ZipFile(archive) as bundle:
            assert {f:bundle.read(f) for f in bundle.namelist()}==members
        (tmp/'results.json').write_text(json.dumps(dict(validation='Cortex-M/LVGL replay',
            zip_sha256=digest(archive.read_bytes()), models=index), indent=2)+'\n')
        (tmp/'SHA256SUMS.txt').write_text(checksums)
        archive.replace(OUT/archive.name)
        (tmp/'SHA256SUMS.txt').replace(OUT/'SHA256SUMS.txt')
        (tmp/'results.json').replace(HERE/'evidence/results.json')
    print(checksums,end='')


if __name__ == '__main__':
    check()
