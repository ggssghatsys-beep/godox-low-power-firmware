from pathlib import Path
import sys,subprocess,shutil,hashlib
if not __debug__ or sys.flags.optimize:
    raise SystemExit("Test7 requires assertions. Remove -O, -OO and PYTHONOPTIMIZE.")
if Path('base.bin').exists():assert Path('base.bin').read_bytes()==Path('Test5.input').read_bytes()
else:shutil.copyfile('Test5.input','base.bin')
subprocess.run([sys.executable,'-B','build.py'],check=True)
assert hashlib.sha256(Path('iT32_V1.18.bin').read_bytes()).hexdigest()=='4bbf87322a668f0ac6e6cd0eb5d7c2cb6a9bb6a80765697ed44b07480f0c5a21'
