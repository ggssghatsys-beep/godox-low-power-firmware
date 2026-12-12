"""Rebuild from the pinned public RC9 navigation BINs. Python 3.9+."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
REV = "55187af9f0c73fb167242d8e02583be0d7b05096"
PORTS = json.loads((ROOT / "ports.json").read_text())
BASE = 0x08008000


def digest(data):
    return hashlib.sha256(data).hexdigest()


def original(port):
    return subprocess.check_output(
        ["git", "show", REV + ":V100/" + port["file"]], cwd=ROOT
    )


def patch(data, port):
    if digest(data) != port["input"]:
        raise ValueError("Wrong navigation baseline for " + port["file"])
    pos = int(port["literal"], 16) - BASE
    key = int(port["key"], 16) - BASE
    current = int(port["current"], 16).to_bytes(4, "little")
    request = int(port["requested"], 16).to_bytes(4, "little")
    if data[pos:pos+4] != current or data[key+0xa4:key+0xa8] != request:
        raise ValueError("Unexpected scene pointer")
    result = data[:pos] + request + data[pos+4:]
    if digest(result) != port["output"]:
        raise ValueError("Output checksum mismatch")
    return result


if __name__ == "__main__":
    out = Path(sys.argv[1])
    out.mkdir(exist_ok=True, parents=True)
    for port in PORTS.values():
        name = port["file"]
        data = (Path(sys.argv[2]) / name).read_bytes() if len(sys.argv)>2 else original(port)
        result = patch(data, port)
        with (out / name).open("xb") as target:
            target.write(result)
        print(digest(result), name)
