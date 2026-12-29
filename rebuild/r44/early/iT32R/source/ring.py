"""使用本次由普通版原厂输入生成的组选环，供圆头重定位。"""
from pathlib import Path
from hashlib import sha256


def ringbase():
    src=Path(__file__).resolve().parents[3]/'origin/iT32_V1.18.bin'
    data=src.read_bytes()
    # 与普通版 build_release.py 以及 Git ab9e0cd59 的发行摘要一致。
    if sha256(data).hexdigest()!='650bd8c987cfce6a79eb7f0088b83b3b93836acf2b50442acfac287a933421cb':
        raise ValueError('组选环输入与普通版构建结果不符')
    return data
