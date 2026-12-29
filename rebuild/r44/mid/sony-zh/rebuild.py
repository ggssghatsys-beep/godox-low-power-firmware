"""仅构建两款灯和原始底座对照，基于 dd4e138 的联合脚本。"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from hashlib import sha256
from pathlib import Path
import rx_badge
import native_off

src = Path(__file__).resolve().parent
root = src.parent
work = src / 'build'
lab = work / 'lab'
inputs = lab / 'inputs'
it = work / 'it'
baseline = work / 'baseline'
guards = src / 'diagnostics'


def verify_images(folder, digests):
    for name, digest in digests.items():
        got = sha256((folder / name).read_bytes()).hexdigest()
        assert got == digest, (name, got, digest)


def finish_it(it):
    # Only the historical stock-X5 image passes through unmodified.
    parent = baseline / 'it'
    manifest = json.loads((parent / 'manifest.json').read_text(encoding='utf-8'))
    name = 'iT32/iT32_V1.18.bin'
    linked = 'iT32R/iT32R_V1.02.bin'
    for other in manifest.keys() - {name, linked}:
        (it / other).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(parent / other, it / other)
    patch = json.loads((it / 'it32.json').read_text(encoding='utf-8'))
    entry = manifest[name]
    assert entry['after'] == patch['parent'] and entry['x5'] == patch['x5']
    entry['after'] = patch['output']
    entry['symbols'].update(patch['symbols'])
    # The container checksum is not a mapped code range.
    assert patch['edits'][-2] == [rx_badge.OFFSET, rx_badge.OFFSET + 4]
    assert patch['edits'][-1] == [0xE1000, 0xE1010]
    for start, end in patch['edits'][:-1]:
        label = 'Receiver badge glyph reader' if start == rx_badge.OFFSET else 'Sony auxiliary zero guard'
        start += 0x0800C000
        end += 0x0800C000
        assert all(end <= int(a, 16) or start >= int(b, 16) for a, b, _ in entry['edits'])
        entry['edits'].append([hex(start), hex(end), label])
    entry['edits'].sort(key=lambda region: int(region[0], 16))

    patch = json.loads((it / 'iT32R/R.json').read_text(encoding='utf-8'))
    entry = manifest[linked]
    assert entry['after'] == patch['parent']
    assert entry['x5'] == sha256((it / linked).read_bytes()[0xA0000:0xE1000]).hexdigest()
    assert patch['edits'][-1] == [0xE1000, 0xE1010, 'MD5']
    assert not entry['symbols'].keys() & patch['symbols'].keys()
    entry['symbols'].update(patch['symbols'])
    entry['after'] = patch['output']
    for start, end, label in patch['edits'][:-1]:
        entry['edits'].append([hex(start + 0x0800C000), hex(end + 0x0800C000), label])
    entry['edits'].sort(key=lambda region: int(region[0], 16))
    (it / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n', encoding='utf-8')


def it_pins(data):
    pins = {name: digest for name, digest in data.items() if name.startswith('it/')}
    if len(pins) != 3:
        raise ValueError('需要普通、圆头及原始底座圆头三组校验值')
    return pins


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--jobs', type=int, default=4, help='number of parallel replays')
    args = parser.parse_args()
    if not __debug__ or os.getenv('PYTHONOPTIMIZE') or args.jobs < 1:
        parser.error('Enable assertions, unset PYTHONOPTIMIZE and use at least one job')
    zig = os.getenv('IT32_ZIG') or shutil.which('zig')
    if not zig:
        import ziglang
        zig = Path(ziglang.__file__).parent / ('zig.exe' if os.name == 'nt' else 'zig')
    assert subprocess.check_output([zig, 'version']).strip() == b'0.16.0', 'Use Zig 0.16.0'
    expected = json.loads((src / 'expected.json').read_text(encoding='utf-8'))
    for folder in (it / 'checks', lab):
        folder.mkdir(exist_ok=True, parents=True)
    expected = it_pins(expected)
    for name in expected:
        family, rel = name.split('/', 1)
        dest = inputs / ('V100' if family == 'v100' else '') / rel
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src / 'inputs' / dest.relative_to(inputs).with_suffix('.input'), dest)
    env = dict(os.environ, IT32_ZIG=str(Path(zig).resolve()), REPO=str(root), LAB=str(lab),
               D7=str(src / 'Test7'), OUT=str(it), SRC=str(src), PYTHONUTF8='1',
               PYTHONDONTWRITEBYTECODE='1', PYTHONPATH=os.getenv('PYTHONPATH', ''))

    def launch(cwd, *params, log=None):
        cmd = [sys.executable, '-B', *map(str, params)]
        print('Running', *cmd[2:], flush=True)
        if log is None:
            subprocess.run(cmd, cwd=cwd, env=env, check=True)
        else:
            with log.open('wb') as f:
                result = subprocess.run(cmd, cwd=cwd, env=env, stdout=f, stderr=subprocess.STDOUT)
            if result.returncode:
                raise RuntimeError(f'{cmd[2]} failed, see {log}')

    # Check that the ordinary Test7 input can itself be built from Test5.
    with tempfile.TemporaryDirectory() as d:
        tmp = Path(d) / 'source'
        shutil.copytree(src / 'Test7/source', tmp)
        launch(tmp, 'rebuild.py', log=it / 'checks/test7-build.log')
        assert (tmp / 'iT32_V1.18.bin').read_bytes() == (inputs / 'iT32/iT32_V1.18.bin').read_bytes()
    print('PASS Test5 -> Test7')
    parents = json.loads((guards / 'parents.json').read_text(encoding='utf-8'))
    parents = it_pins(parents)
    assert parents.keys() == expected.keys()
    launch(src, 'build.py', inputs, baseline / 'it')
    verify_images(baseline, parents)
    print('PASS three baseline SHA-256 values', flush=True)
    pre_off = work / 'pre-off'
    old_it = pre_off / 'it'
    previous = json.loads((guards / 'pre_off.json').read_text(encoding='utf-8'))
    previous = it_pins(previous)
    assert previous.keys() == expected.keys()
    launch(guards, 'it32_guard.py', baseline / 'it', old_it)
    prior = json.loads((guards / 'pre_swipe.json').read_text(encoding='utf-8'))
    prior = it_pins(prior)
    assert prior.keys() == expected.keys()
    linked = Path('iT32R/iT32R_V1.02.bin')
    assert prior['it/' + linked.as_posix()] == parents['it/' + linked.as_posix()]
    assert prior['it/iT32/iT32_V1.18.bin'] == previous['it/iT32/iT32_V1.18.bin']
    assert prior['it/iT32R-stock/iT32R_V1.02.bin'] == expected['it/iT32R-stock/iT32R_V1.02.bin']
    launch(guards, 'it32r_standby.py', baseline / 'it' / linked, old_it / linked.parent)
    launch(guards, 'it32r_standby_check.py', baseline / 'it' / linked, old_it / linked,
           baseline / 'it/manifest.json', log=it / 'checks/standby-static.json')
    finish_it(old_it)
    verify_images(pre_off, previous)
    native_off.restore(pre_off, work, previous)
    verify_images(work, expected)
    launch(guards, 'native_off_check.py', log=work / 'native-off-static.json')
    print('PASS native OFF and unchanged stock-X5', flush=True)
    print('PASS three SHA-256 values', flush=True)


if __name__ == '__main__':
    main()
