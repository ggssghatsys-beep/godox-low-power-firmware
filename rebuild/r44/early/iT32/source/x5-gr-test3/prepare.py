from build_preflash import build as first
from build_rx import build as second
from pathlib import Path
from hashlib import sha256
raw=second(first(Path('mounted.bin').read_bytes()))
assert sha256(raw).hexdigest()=='9af10d91485edeb848d4ed5d282afddc0fc42f366e5b10985b91bc6a6dbbc0bf'
p=Path('base.bin')
if p.exists() and p.read_bytes()!=raw:raise FileExistsError(p)
p.write_bytes(raw)
