"""Compose per-mount Zoom, Step and current drawer producers using their own compilers."""
from pathlib import Path
import json
import runpy
import sys
import tempfile

HERE = Path(__file__).resolve().parent
RC2 = HERE.parent
sys.path[:0] = [str(RC2 / name) for name in ('zoom', 'step', 'drawer')]
import build_zoom as zoom
import build_step_ui as step
import build_drawer as drawer

L = step.linker
BASE = L.BASE
OUT = HERE / 'candidate'


def require(ok, message):
    if not ok:
        raise ValueError(message)


def bounds(edit):
    if 'offset' in edit:
        return int(edit['offset'], 0), int(edit['end_exclusive'], 0)
    return edit['start'], edit['end']


def overlaps(interval, other):
    a, b = interval
    c, d = other
    return a < d and c < b


def placement(model, rc1, image, reserved):
    _, _, spans = L.prepare(model, rc1)
    # Decoded resource tails only. Respect each RC1 component's high water mark.
    claims = L.record('space/reservations.json')['reservations'][model]
    rc1_edits = L.record('integration/ordinary-rc1/manifest.json')[model]['edits']
    for c in claims:
        if c['owner'] not in ('radio', 'system-standby-poweroff', 'system-allshoot'):
            continue
        start, end = c['start'], c['end']
        used = max(e['end'] for e in rc1_edits if e['component'] not in ('pictures', 'pictures-rle') and overlaps((start, end), bounds(e)))
        spans.append(((used + 3) & ~3, end))
    for a, b in reserved:
        spans = [(lo, hi) for start, end in spans for lo, hi in
                 ((start, min(end, a)), (max(start, (b + 3) & ~3), end)) if lo < hi]
    for a, b in spans:
        require(image[a:b] == b'\xff' * (b-a), f'occupied resource tail {a:#x}')
    return sorted(spans)


def sync_hook(objdir, image):
    _, symbols = L.elf((objdir/'out.elf').read_bytes())
    # Read the input section length from this build; never scan neighboring functions.
    sections, _ = L.elf((objdir/'sync.o').read_bytes())
    size = len(sections['.text.drawer'][1])
    start = symbols['drawer'] & ~1
    target = symbols['sender'] & ~1
    ins = L.DIS.disasm(image[start-BASE:start-BASE+size], start)
    site, = [i.address for i in ins if i.mnemonic == 'bl' and int(i.op_str[1:], 0) == target]
    return site-BASE, target, symbols


def build(work, model='F'):
    require(__debug__, 'run with assertions enabled')
    image, zr = zoom.build(model, work)
    name = zr['file']
    rc1 = (L.PARENT/name).read_bytes()
    require(L.sha(rc1) == L.PINS[model] and image == (RC2/'zoom/candidate'/name).read_bytes(), 'RC1 or Zoom pin')
    step_image, sr = step.build(model)
    require(step_image == (RC2/'step/candidate'/name).read_bytes(), 'Step published image mismatch')
    stepped = step.apply(image, sr['edits'])
    zoom_bounds = [bounds(e) for e in zr['edits']]
    pic = zr['picture_reserve']
    owned = zoom_bounds + [(int(pic['file_start'], 0), int(pic['file_end_exclusive'], 0))] + [bounds(e) for e in zr['pictures']['edits']]
    for e in sr['edits']:
        require(not any(overlaps(bounds(e), span) for span in owned), ('Step overlaps Zoom', e['section']))
    owned += [bounds(e) for e in sr['edits']]
    spans = placement(model, rc1, stepped, owned)
    site, target, syms = sync_hook(work/'obj', image)
    edits, drawer_syms = drawer.make_layer(model, stepped, spans, sync_site=site, sync_target=target)
    gates = {}
    for e in edits:
        if e['section'] == 'sync_role_availability':
            require(bounds(e) == (site, site+4) and bytes.fromhex(e['before']) == L.branch(site, target-BASE, True), 'Sync gate differs from ELF')
            require(sum(overlaps((site, site+4), span) for span in zoom_bounds) == 1, 'Sync relocation outside Zoom')
        else:
            require(not any(overlaps(bounds(e), span) for span in owned), ('Drawer overlaps parent', e['section']))
        if e['section'].startswith('.p'):
            require(any(a <= e['start'] < e['end'] <= b for a,b in spans), 'unclaimed payload')
        if 'role_availability' in e['section']:
            at = e['start']
            i, = L.DIS.disasm(stepped[at:at+4], BASE+at)
            require(i.mnemonic == 'bl', (e['section'], 'expected call'))
            gates[e['section']] = dict(file=hex(at), pc=hex(BASE+at), target=i.op_str[1:], preimage=e['before'], replacement=e['after'])
    require('sync_role_availability' in gates, 'drawer recipe missing Sync gate')
    edits.sort(key=lambda e: e['start'])
    candidate = step.apply(stepped, edits)
    require(step.apply(step.apply(candidate, edits, True), sr['edits'], True) == image, 'Zoom rollback')
    undo_zoom = runpy.run_path(str(RC2/'zoom/compose.py'))['edits']
    require(undo_zoom(undo_zoom(image, zr['pictures']['edits'], True), zr['edits'], True) == rc1, 'RC1 rollback')
    sources = [p for p in (RC2/'drawer').iterdir() if p.suffix in ('.c','.h','.S','.json') or p.name.startswith(('build_', 'profile', 'map', 'mount')) and p.suffix=='.py']
    return candidate, dict(model=model, file=name, rc1_sha256=L.sha(rc1), zoom_picture_sha256=L.sha(image),
        step_parent_sha256=sr['parent_sha256'], standalone_step_sha256=L.sha(step_image), stepped_zoom_sha256=L.sha(stepped), sha256=L.sha(candidate),
        drawer_inputs={p.name:L.sha(p.read_bytes()) for p in sorted(sources)},
        picture_reserve=pic, drawer_regions_file=[[hex(a),hex(b)] for a,b in spans],
        hooks=gates, **({'legacy_sync_file':'0x7b0a2'} if model=='F' else {}), gesture_entries={k:hex(syms[k]) for k in ('drawer','sender','valid','eligible')},
        drawer_entries={k:hex(drawer_syms[k]) for k in ('install_select_light','install_picker','select_light_available','install_step')},
        layers={'step':sr['edits'], 'drawer':edits})


def write_model(model):
    with tempfile.TemporaryDirectory() as tmp:
        image, record = build(Path(tmp), model)
    OUT.mkdir(exist_ok=True)
    (OUT/record['file']).write_bytes(image)
    (OUT/f'{model}.json').write_text(json.dumps(record, indent=2)+'\n')
    print(model, record['sha256'], flush=True)


if __name__ == '__main__':
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--models', default='CNOSF')
    for mount in parser.parse_args().models:
        write_model(mount)
