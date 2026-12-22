"""Inputs pinned against the seven Phase 4A final parents in sony-zh/build."""
from collections import Counter
import hashlib
import json
from pathlib import Path

H = Path(__file__).resolve().parent
SRC = H.parent
BASE = SRC / 'build'
V = SRC.parent / 'V100/source/multi-layout02'
# SHA-256 of the original, unmodified parent metadata, including whitespace.
PINS = {
    'parents.json': 'ce48bf2319b0d3b0bfd6415858995f3f745ec9d62ebf0c4660e3773c81179b7e',
    'it/manifest.json': '9c25669187fef721c2bdc0110b8f1a29ac64f3314bb20c85e32c20c4250e4404',
    'v100/C.json': '3a8b3c9ad2eca41dd053fb0aabb1dceb2954fc4e2a9447aad1d500f7f606ccbd',
    'v100/F.json': '9df0b7c51a65fa92787ead6dd3b9108bfd2cdf04c5f9eef91edbe65d5c679dbe',
    'v100/N.json': 'e2463566797e4394e89cec47fd94802091d6180ec0c81c09229a05fc2f6d3b1a',
    'v100/O.json': '6e1fd2495c9f5332f426658a04746cce2e04ef5231a9038820d83c9913a55704',
    'v100/S.json': '0192b93221a521bf84bae4ba2fbe0aedd7e50ec2c21a9b77c2860d5746a8bb95',
}


def pinned(key='parents.json'):
    raw = ((H if key == 'parents.json' else BASE) / key).read_bytes()
    if hashlib.sha256(raw).hexdigest() != PINS[key]:
        raise RuntimeError(f'Parent manifest mismatch {key}')
    return json.loads(raw)


def manifest(name):
    if name.startswith('it/'):
        meta = pinned('it/manifest.json')[name[3:]]
        tags = {'guard': 2}
        if name.startswith('it/iT32R/'):
            tags.update(sony=1, standby=1, standby_led=1)
        else:
            tags['Sony auxiliary zero guard'] = 2
        digest = meta['after']
    else:
        mount = Path(name).name[4]
        meta = pinned(f'v100/{mount}.json')
        tags = {'V100 request guard': 3, 'input_gate': 1, 'end_contact': 1, 'swipe': 1}
        if mount != 'N':
            tags['defer_panel'] = 1
        digest = meta['output']
    counts = Counter(tag for _, _, tag in meta['edits'])
    if digest != pinned()[name] or any(counts[tag] != n for tag, n in tags.items()):
        raise RuntimeError(f'Parent digest or protection tags differ for {name}')
    return meta, tags


def check_glyphs(name, edits):
    # Original reader pointers outside the reclaimed code/font pools.
    expected = (23, 2) if name.startswith('it/iT32R/') else (29, 1)
    counts = Counter(tag for _, _, tag in edits)
    actual = counts['glyph_read'], counts['large_glyph']
    if actual != expected:
        raise RuntimeError(f'{name} glyph redirects {actual} expected {expected}')


def source_digest():
    # A single identity for the seven-image source set. Exclude outputs,
    # expected digests, standalone tests, timestamps and absolute paths.
    files = [p for p in H.iterdir() if p.suffix in ('.c', '.h', '.S')]
    files += [H / n for n in ('build_master.py', 'toolchain.py', 'it_map.py', 'it_build.py', 'v100_build.py', 'local.py', 'provenance.py', 'vfont.py', 'v100_abi.py',
                              'subset.hex', 'parents.json', 'zoom_mounts.json')]
    files += [SRC / n for n in ('elf.py', 'linkbuild.py', 'packfont.py', 'words.py', 'native.h',
              'flash_math.h', 'edit.h', 'digits.h', 'radioR.S', 'glyphR.c',
              'Test7/source/radio.S', 'Test7/source/glyph.c')]
    files += [V / 'hooks.S', V / 'mounts.json']
    hashes = {str(p.relative_to(SRC.parent)): hashlib.sha256(p.read_bytes()).hexdigest() for p in files}
    return hashlib.sha256(json.dumps(hashes, sort_keys=True).encode()).hexdigest()
