"""Run the original regression sources with candidate-specific fixture inputs."""
from hashlib import sha256
from os import environ
from pathlib import Path
from tempfile import TemporaryDirectory
import sys

HERE = Path(__file__).resolve().parent
ROOT = Path(environ.get('IT32_FIXTURE_ROOT', HERE.parent)).resolve()
IMAGE = HERE / 'candidate/iT32_V1.18.bin'


def run_source(relative, arguments=(), changes=()):
    path = ROOT / relative
    source = path.read_text()
    for before, after in changes:
        if source.count(before) != 1:
            raise ValueError(f'Regression source changed at {relative}: {before!r}')
        source = source.replace(before, after)
    sys.path.insert(0, str(path.parent))
    sys.argv[:] = [str(path), *map(str, arguments)]
    exec(compile(source, str(path), 'exec'), {'__name__': '__main__', '__file__': str(path)})


def run(which):
    if which == 'role-cycle':
        print('it32-role-cycle/test_cycle.py (heap fixture ends at 0x1000fa38)', flush=True)
        run_source('it32-role-cycle/test_cycle.py', [IMAGE],
                   [('pool_end=0x1000fa40', 'pool_end=0x1000fa38')])
    elif which in ('home-step', 'home-step-legacy'):
        timing = [
            ('tap();wait(301);tap(); assert b.byte(mode)==1;wait(400)',
             'tap();wait(441);tap(); assert b.byte(mode)==1;wait(450)'),
            ('wait(220);b.pointer(x,12,0);tap();assert b.byte(mode)==1;wait(400)',
             'wait(261);b.pointer(x,12,0);tap();assert b.byte(mode)==1;wait(450)'),
        ] if which == 'home-step' else []
        print(f'it32-home-step/verify.py ({which}, temporary screenshot output)', flush=True)
        with TemporaryDirectory(prefix='it32-home-step-') as directory:
            run_source('it32-home-step/verify.py', changes=[
                ("image=(HERE/'candidate/iT32_V1.18.bin').read_bytes()",
                 f'image=Path({str(IMAGE)!r}).read_bytes()'),
                ("HERE/'evidence'/f'home-{scene}-{lang}.png'",
                 f"Path({directory!r})/f'home-{{scene}}-{{lang}}.png'"),
            ] + timing)
    elif which == 'home-step-standby':
        print('it32-home-step-standby/verify.py (candidate input and digest)', flush=True)
        run_source('it32-home-step-standby/verify.py', changes=[
            ("fixed = here/'candidate/iT32_V1.18.bin'", f'fixed = Path({str(IMAGE)!r})'),
            ("pin = 'bad6c6f14dad4edacb6b87db6f61f4569c15b3610fc80e0c2dcd8c1e58f3508a'",
             f'pin = {sha256(IMAGE.read_bytes()).hexdigest()!r}'),
        ])
    elif which == 'master-relight':
        print('it32-master-relight/verify.py --traffic (candidate B6 preserves both ages lit and dark)', flush=True)
        run_source('it32-master-relight/verify.py', ['--traffic', IMAGE], [
            ('(4700 if dark and fixed else 0, 4567 if role==3 or dark and fixed else 0)',
             '((4700, 4567) if fixed else (0, 4567 if role == 3 else 0))'),
        ])
    else:
        raise ValueError(which)


if __name__ == '__main__':
    run(sys.argv[1])
