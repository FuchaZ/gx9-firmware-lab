#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
造「签名区全零 + 版本递增」的只读实验包（不重签名）。

用途：验证 updater 是否对「无签名包」放行。
      只放到卡上、进回放模式，**看是否弹更新确认，不要按「是」**。

包内容：
  - program 段：与官方 1.5 逐字节相同（不改任何代码）
  - 签名区 0x220..0x260：全 0
  - 版本字 0x1C / 0x2BC：默认 0x0153（高于当前 flash 的 0x0152）
  - CRC@0x40：按 0x200 之后重算

用法：
    python tools/gx9_mksigzero.py [out.bin] [--to 0x0153]
"""
from __future__ import annotations

import hashlib
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_build as B  # noqa: E402


def main() -> int:
    out = Path(sys.argv[1]) if len(sys.argv) > 1 and not sys.argv[1].startswith("--") \
        else Path("out/packages/GX9_sigzero_v153.bin")
    to = 0x0153
    if "--to" in sys.argv:
        to = int(sys.argv[sys.argv.index("--to") + 1], 16)

    data = bytearray(B.PKG.read_bytes())
    B.check_official(data)          # 必须是官方 1.5 底包

    cur = [struct.unpack_from("<H", data, o)[0] for o in B.VERSION_OFFSETS]
    data[B.SIG_OFF:B.SIG_OFF + B.SIG_LEN] = bytes(B.SIG_LEN)   # 签名区清零
    for o in B.VERSION_OFFSETS:
        struct.pack_into("<H", data, o, to)
    struct.pack_into("<I", data, B.CRC_OFF,
                     zlib.crc32(bytes(data[B.CRC_BODY_OFF:])) & 0xFFFFFFFF)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(data))
    print(f"底包版本 {cur[0]:#06x}/{cur[1]:#06x} → {to:#06x}/{to:#06x}")
    print(f"签名区 0x220..0x260：全 0（{B.SIG_LEN} B）")
    print(f"✅ 写出 {out}  ({len(data):,} B)")
    print(f"   sha256 {hashlib.sha256(bytes(data)).hexdigest()}")
    print()
    print("⚠️ 只用于「看是否弹更新确认」；不要按「是」去刷。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
