"""Shared SHA-256-verified firmware loader for master-ui test suites."""
import hashlib
import json
from testv import Board, H, cfg


def load_v100(m, *, start_multi=True, verify_sha=True):
    c = cfg[m]
    path = H / "output/v100" / c["name"]
    data = path.read_bytes()
    meta = json.loads(path.with_suffix(".json").read_text())
    if verify_sha and hashlib.sha256(data).hexdigest() != meta["output"]:
        raise AssertionError(f"{path.name} SHA-256 mismatch")
    return Board(m, data, start_multi=start_multi), c, meta["symbols"]
