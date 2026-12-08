#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
造「对方同款最小改动 + 清签名」GX9 包。

program 明文改动（4 处 / 189 B）：
  0x03E9F000..0x03E9F097  152 B  loader stub（loader_gx9.bin 前 0x98 B）
  0x03E9F100..0x03E9F11F   32 B  loader_status（全 0）
  0x03F60002                1 B  版本字（0x51 → 0x53）
  0x0407D030..0x0407D033   4 B  bl 0x03E9F000（应为 21 f6 e6 ff）

包头：
  版本字 0x1C / 0x2BC → 0x0153
  签名区 0x220..0x260 → 全 0（不重签名）
  CRC@0x40 → 按 0x200 之后重算

用法：
    python tools/gx9_make_minimal.py --stub <loader_gx9.bin> [out.bin]

目的：验证「program 改过 + 清签名」能否被 updater 接受（对方 1.54 的同一形态）。
"""
from __future__ import annotations

import hashlib
import struct
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_patch as P  # noqa: E402
import gx9_build as B  # noqa: E402

DEFAULT_VERSION = 0x0153
STUB_SLOT = 0x83E9F000
STATUS_SLOT = 0x83E9F100
VER_BYTE = 0x83F60002
HOOK = 0x8407D030


def main() -> int:
    args = sys.argv[1:]
    if "--stub" not in args:
        print(__doc__)
        return 1
    version = DEFAULT_VERSION
    if "--version" in args:
        version = int(args[args.index("--version") + 1], 0)
    stub_path = Path(args[args.index("--stub") + 1])
    out = (Path(args[0]) if args and not args[0].startswith("--")
           else P.ROOT / "out" / "packages" / f"GX9_minimal_v{version & 0xFF:02x}.bin")
    stub = stub_path.read_bytes()
    if len(stub) < 0x120:
        print(f"⛔ stub 太短：{len(stub)} < 0x120")
        return 1

    data = bytearray(B.PKG.read_bytes())
    B.check_official(data)
    prog = P.find_program(data)
    raw = data[prog["file_offset"]:prog["file_offset"] + prog["size"]]
    aes5 = P._load_aes5()
    key = bytes.fromhex(P.KEY_HEX)
    plain = bytearray(aes5.cbc(raw, key, bytes.fromhex(prog["iv"]),
                               encrypt=False, rounds=5))
    if hashlib.sha256(plain).hexdigest() != prog["sha256"]:
        print("⛔ program 解密后 SHA-256 不符")
        return 1

    hook_new = P.make_bl(HOOK, STUB_SLOT)
    if hook_new.hex() != "21f6e6ff":
        print(f"⛔ hook 编码不是 21f6e6ff：{hook_new.hex()}")
        return 1

    patches = [
        (P.linked(STUB_SLOT), stub[0:0x98], "stub 152 B"),
        (P.linked(STATUS_SLOT), stub[0x100:0x120], "status 32 B"),
        (P.linked(VER_BYTE), bytes([version & 0xFF]), "version byte"),
        (P.linked(HOOK), hook_new, "hook bl"),
    ]
    for off, nb, _note in patches:
        plain[off:off + len(nb)] = nb

    # 重加密 program（只从首个改动块开始）
    first = min(off for off, _nb, _n in patches)
    b = (first // 16) * 16
    if b == 0:
        new_raw = aes5.cbc(bytes(plain), key, bytes.fromhex(prog["iv"]),
                           encrypt=True, rounds=5)
    else:
        tail = aes5.cbc(bytes(plain[b:]), key, raw[b - 16:b], encrypt=True, rounds=5)
        new_raw = raw[:b] + tail

    fw = bytearray(data)
    rec = prog["rec_at"]
    fw[rec + 0x1C:rec + 0x3C] = hashlib.sha256(bytes(plain)).digest()
    fw[prog["file_offset"]:prog["file_offset"] + prog["size"]] = new_raw

    for o in B.VERSION_OFFSETS:
        struct.pack_into("<H", fw, o, version)
    fw[B.SIG_OFF:B.SIG_OFF + B.SIG_LEN] = bytes(B.SIG_LEN)
    struct.pack_into("<I", fw, B.CRC_OFF,
                     zlib.crc32(bytes(fw[B.CRC_BODY_OFF:])) & 0xFFFFFFFF)

    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(fw))
    print(f"✅ {out}  ({len(fw):,} B)")
    print(f"   sha256 {hashlib.sha256(bytes(fw)).hexdigest()}")
    print(f"   版本 {version:#06x} / 签名区全 0 / hook {hook_new.hex()}")
    print("   ⚠️ 仅用于验证「改过 program + 清签名」能否被接受；不要按是之外的操作")
    return 0


if __name__ == "__main__":
    sys.exit(main())
