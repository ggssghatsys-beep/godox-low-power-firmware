"""在全新的输出目录中复用仓库源码，隔离各阶段同名文件。"""
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def copy_sources(src, dst):
    # 排除以往发布文件、旧流程的固定输入及本机构建产物。
    skip = shutil.ignore_patterns("*.input", "*.bin", "*.zip", "*.elf", "*.o",
                                  "build", "output", "inputs", "__pycache__", "*.pyc")
    shutil.copytree(src, dst, dirs_exist_ok=True, ignore=skip)


def prepare(work):
    if not work.is_dir() or any(work.iterdir()):
        raise ValueError("需要空的工作目录")
    if work.resolve().is_relative_to(ROOT):
        raise ValueError("请把输出目录放在仓库之外")
    for folder in ("origin", "early", "late"):
        copy_sources(HERE / folder, work / folder)
    shutil.copyfile(HERE / "late.py", work / "late.py")
    # C15 依赖此历史工具的固定摘要，母版的扩展接口只在 mid 生效。
    shutil.copyfile(ROOT / "sony-zh/elf.py", work / "late/elf.py")
    early = work / "early"
    ordinary = Path("iT32/source")
    round_head = Path("iT32R/source")
    for path in (ordinary / "x5-ttl-test5", round_head):
        copy_sources(ROOT / path, early / path)
    copy_sources(early / ordinary, early / round_head / "upstream" / ordinary)
    for path in (Path("sony-zh"), Path("V100/source"), ordinary / "r44", round_head):
        copy_sources(ROOT / path, work / "mid" / path)
    copy_sources(HERE / "mid", work / "mid")


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
