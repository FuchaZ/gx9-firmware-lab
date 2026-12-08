#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
把现有 GX9 包的版本字 +1（或改成指定值），重算 CRC、重签名。

用途：造「版本号更高」的回滚包。例如当前 flash 是 0x0152，想回滚到
      内容等于 3key 的包，但 3key 包也是 0x0152 —— updater 可能因此拒绝。
      本工具把它变成 0x0153，内容一字不动。

用法：
    python tools/gx9_bumpver.py <src.bin> <dst.bin> [--to 0x0153]

约定（与 gx9_build.py / gx9_patch.py 一致）：
    VERSION_OFFSETS = (0x1C, 0x2BC)
    CRC_OFF = 0x40, CRC_BODY_OFF = 0x200
    SIG_OFF = 0x220, SIG_LEN = 64
"""
from __future__ import annotations

import json
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_build as B  # noqa: E402


def main() -> int:
    args = sys.argv[1:]
    if len(args) < 2:
        print(__doc__)
        return 1
    src, dst = Path(args[0]), Path(args[1])
    data = bytearray(src.read_bytes())
    if data[:4] != b"UPD\0":
        print("⛔ 不是 UPD 包")
        return 1
    if data[0x0C:0x0C + len(B.MODEL)] != B.MODEL:
        print("⛔ 型号不是 MC282")
        return 1

    cur = [struct.unpack_from("<H", data, o)[0] for o in B.VERSION_OFFSETS]
    if "--to" in args:
        target = int(args[args.index("--to") + 1], 16)
        new = [target, target]
    else:
        new = [v + 1 for v in cur]
    if any(n > 0xFFFF for n in new):
        print("⛔ 版本字溢出")
        return 1

    for o, v in zip(B.VERSION_OFFSETS, new):
        struct.pack_into("<H", data, o, v)

    gs = B._load_sign()
    kp = json.loads(B.KEY_FILE.read_text())
    d = int(kp["d"], 16)
    pub = gs.pub_le(d)

    ext = gs.extent(bytes(data))
    sig = gs.sign(d, ext)
    data[B.SIG_OFF:B.SIG_OFF + B.SIG_LEN] = sig
    if not gs.verify(pub, ext, sig):
        print("⛔ 重签名后自检失败")
        return 1
    struct.pack_into("<I", data, B.CRC_OFF,
                     zlib.crc32(bytes(data[B.CRC_BODY_OFF:])) & 0xFFFFFFFF)

    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(bytes(data))
    print(f"版本字 {cur[0]:#06x}/{cur[1]:#06x} → {new[0]:#06x}/{new[1]:#06x}")
    print(f"✅ 写出 {dst}  ({len(data):,} B)")
    print(f"   sha256 {__import__('hashlib').sha256(bytes(data)).hexdigest()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
