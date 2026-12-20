"""Replay each firmware suite once and keep separate, complete logs."""

from suite_guard import MIN_PASS
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess
import sys

H = Path(__file__).resolve().parent


def replay(name):
    log = H / "output" / (name + ".log")
    with log.open("wb") as f:
        result = subprocess.run(
            [sys.executable, "-B", "-u", H / (name + ".py")],
            cwd=H,
            stdout=f,
            stderr=subprocess.STDOUT,
        )
    passed = sum(line.startswith("PASS ") for line in log.read_text().splitlines())
    print(name, passed, "checks", result.returncode, log, flush=True)
    return result.returncode == 0 and passed >= MIN_PASS[name]


if __name__ == "__main__":
    from verify_master import verify_all

    # Verify the complete image set before creating or truncating any logs.
    verify_all()
    with ThreadPoolExecutor(max_workers=3) as pool:
        ok = list(pool.map(replay, MIN_PASS))
    sys.exit(0 if all(ok) else 1)
