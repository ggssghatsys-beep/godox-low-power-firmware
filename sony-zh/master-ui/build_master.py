"""Build the seven Godox master-UI distribution firmware images (iT32, iT32R, V100 C/F/N/O/S)."""

import subprocess
import sys

if not __debug__ or sys.flags.optimize:
    raise RuntimeError("Firmware builds require normal Python execution without -O or -OO")

from toolchain import H, cfg, require, zig
from it_build import it
from v100_build import v100


def main(argv=None):
    ver = subprocess.run([zig, "version"], capture_output=True, text=True, check=True).stdout.strip()
    require(ver == "0.16.0", f"zig version {ver}")
    targets = (sys.argv[1:] if argv is None else argv) or ["0", "1", *cfg]
    for name in targets:
        if name in ("0", "1"):
            it(int(name), H / "output")
        else:
            v100(name, H / "output")


if __name__ == "__main__":
    main()
