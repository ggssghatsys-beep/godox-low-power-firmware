#!/usr/bin/env python3
"""Godox 改版固件防刷错与 SHA-256 核对工具（零依赖）"""
import hashlib, sys
from pathlib import Path

MODELS = {
    "iT32_V1.18.bin":  ("iT32 普通版（X5 联动）", "仅限普通 iT32！严禁刷入 iT32R"),
    "iT32R_V1.02.bin": ("iT32R X5 联动版（六卡口通用）", "仅限 iT32R！严禁刷入普通 iT32"),
    "V100S_V1.06.bin": ("V100S · 索尼口", "仅限索尼口 V100S，不可跨卡口混刷"),
    "V100C_V1.11.bin": ("V100C · 佳能口", "仅限佳能口 V100C，不可跨卡口混刷"),
    "V100F_V1.03.bin": ("V100F · 富士口", "仅限富士口 V100F，不可跨卡口混刷"),
    "V100N_V1.05.bin": ("V100N · 尼康口", "仅限尼康口 V100N，不可跨卡口混刷"),
    "V100O_V1.04.bin": ("V100O · OM SYSTEM / 松下口", "仅限 M43 口 V100O，不可跨卡口混刷"),
}

HEX_DIGITS = frozenset("0123456789abcdefABCDEF")


def parse_sums(path: Path):
    try:
        text = path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return []
    entries = []
    for line in text.splitlines():
        parts = line.strip().split(None, 1)
        if len(parts) != 2:
            continue
        digest, rel = parts[0].lower(), parts[1].strip()
        if rel.startswith("*"):
            rel = rel[1:]
        if len(digest) == 64 and all(c in HEX_DIGITS for c in digest) and rel:
            entries.append((digest, rel))
    return entries


def load_sums(base: Path):
    sums = {}
    seen = set()
    for cand in (Path.cwd() / "SHA256SUMS.txt", base / "SHA256SUMS.txt", base.parent / "SHA256SUMS.txt"):
        key = cand.resolve()
        if key in seen or not cand.is_file():
            continue
        seen.add(key)
        entries = parse_sums(cand)
        if entries:
            for digest, rel in entries:
                sums.setdefault(digest, []).append(Path(rel).name)
            break
    return sums


def discover_targets(here: Path):
    targets = sorted(p for p in Path.cwd().glob("*.bin") if p.is_file())
    if targets:
        return targets
    release_root = here.parent
    sums_file = release_root / "SHA256SUMS.txt"
    if sums_file.is_file():
        ordered = []
        for _, rel in parse_sums(sums_file):
            cand = release_root / rel
            if cand.suffix.lower() == ".bin" and cand.is_file():
                ordered.append(cand)
        if ordered:
            return ordered
    for sub in ("iT32", "iT32R", "V100"):
        subdir = release_root / sub
        if subdir.is_dir():
            targets.extend(sorted(p for p in subdir.glob("*.bin") if p.is_file()))
    return targets


def main():
    here = Path(__file__).resolve().parent
    sums = load_sums(here)
    args = [Path(a) for a in sys.argv[1:]]
    if args:
        targets = []
        for p in args:
            if p.suffix.lower() != ".bin":
                print(f"[跳过] 非 .bin 参数已忽略: {p}")
                continue
            targets.append(p)
        if not targets:
            print("未提供有效的 .bin 固件文件参数。请传入 .bin 文件路径。")
            return 1
    else:
        targets = discover_targets(here)
    if not targets:
        print("未找到 .bin 固件文件。请把 .bin 文件拖到本脚本上，或在包含 .bin / 发布根目录（含 iT32/、iT32R/、V100/）下运行。")
        return 1
    ok_all = True
    for p in targets:
        if not p.is_file():
            print(f"[失败] 文件不存在或非普通文件: {p}")
            ok_all = False
            continue
        try:
            data = p.read_bytes()
        except OSError as exc:
            print(f"[失败] 无法读取文件 {p}: {exc}")
            ok_all = False
            continue
        h = hashlib.sha256(data).hexdigest().lower()
        matched = list(dict.fromkeys(sums.get(h, [])))
        print("=" * 60)
        print(f"文件: {p.name} ({len(data):,} 字节)")
        print(f"SHA-256: {h}")
        if matched:
            name = p.name if p.name in matched else matched[0]
            label, warn = MODELS.get(name, (name, "请核对机型"))
            if p.name != name and p.name in MODELS:
                actual_label, _ = MODELS[p.name]
                print("[严重错误] 跨机型改名错配！严禁刷入！")
                print(f"  当前文件名声称为: {p.name} ({actual_label})")
                print(f"  实际 SHA-256 属于: {name} ({label})")
                print(f"  刷机风险: {warn}")
                ok_all = False
            else:
                print(f"[通过] 校验匹配: {label}")
                print(f"刷机提醒: {warn}")
                if name != p.name:
                    print(f"注意: 文件被重命名，原始官方包内名称为 {name}")
        else:
            print("[警告] 未在当前 SHA256SUMS.txt 中找到匹配项！请勿盲目刷入，先确认文件完整或版本是否一致。")
            ok_all = False
    print("=" * 60)
    return 0 if ok_all else 1


if __name__ == "__main__":
    sys.exit(main())
