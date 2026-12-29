"""Install the full-journal snapshot retry. The main builder owns the package digest."""
from hashlib import sha256

BASE = 0x0800C000
START = 0x0808DB00
SITE = 0x080A8530
# Linked snapshot.S, with snapshot.ld. The caller needs only Python.
CODE = bytes.fromhex(
    "70b50446154612f0fff802282ad1164e96f88800802809d3c5f770fc000b96f8"
    "8810401a00f07f0002281ad33068c0f3425008300021002212f090f930b92046"
    "0b212a46bde8704012f0deb811f022f938b9c5f753fcc0f3063040f0800086f8"
    "8800012070bd00003cfd0010"
)
# Covers the caller ABI, persisted step field and preset cursor, the original
# allocator and compactor, and both forms of the pending-snapshot check.
ABI_RANGES = (
    (0x080533FC, 0x08053410, "aff9d2e732719ef1fc6a61c76624f2a5e2491fec774da4bb3031556498be0375"),
    (0x080A8500, 0x080A853C, "7382d5ae2b073626a7d5f0fc2e66b6ff25ca89291bea60f3c25cbfcb5f7d74c2"),
    (0x080A3584, 0x080A360E, "2627704eea6f4bc58ac6eb7e204744f5587c79a8e9ad2ccfac6ca42e1352ddbf"),
    (0x080A8332, 0x080A84B4, "87fc5acd247b6e017c43acdcda7e8fca2117fa1337125c6c626860a7289d02c1"),
    (0x0809FD08, 0x0809FE5C, "19c253f8bc5e30220ac080eea4e5c1e2fc42d0085c4d150c3d6861b6e1e56739"),
    (0x0809FE5C, 0x0809FF48, "850b6dfb8149c94f18c0324d24380ffdac63ea7f321a8040ea4dcaa2aff9a55d"),
    (0x0809FF48, 0x080A0030, "92bd6efa88fe929367a6dcacd9f8f16a07bee3c399a7cbbdc2ad0307d90421f2"),
    (0x080A85F4, 0x080A8678, "1806c4274a34bbf56784761f25baaf63fdf4255cbc42a25c51e1870c75a56636"),
    (0x0809ED42, 0x0809ED94, "9f89086cb2eebf745a588805b505f4be1d55ecf8d51bf607151f3df6cf5b6d1f"),
    (0x0809ED94, 0x0809EDBC, "4f2b3be25dca745de7dc79c09ce7e98035b46b66e31905d38cb0949d9fa9e361"),
    (0x0809FCA8, 0x0809FCC8, "52459c32f2e3746a8674743724ff0f4320e26ef46328ea91200a2dc945278ec3"),
)


def apply(image: bytearray) -> None:
    if not isinstance(image, bytearray):
        raise TypeError("apply requires a bytearray")
    if len(image) != 0xE1028:
        raise ValueError("unexpected iT32 package size")
    for start, end, digest in ABI_RANGES:
        if sha256(image[start - BASE:end - BASE]).hexdigest() != digest:
            raise ValueError(f"journal dependency mismatch at {start:#010x}")
    if image[START - BASE:START - BASE + len(CODE)] != b'\xff' * len(CODE):
        raise ValueError(f"snapshot payload window occupied at {START:#010x}")
    image[START - BASE:START - BASE + len(CODE)] = CODE
    image[SITE - BASE:SITE - BASE + 4] = bytes.fromhex('e5f7e6fa')  # bl snapshot_program
