"""造高版本回滚包：内容 = 当前固件（minimal_v153 的 program `fa7b3d2b`），
只把版本字抬到 0x0174，保证 updater 不会以“降级”为由拒绝回滚。"""
from __future__ import annotations

import hashlib
import struct
import sys
import zlib
from pathlib import Path

HERE = Path(__file__).resolve().parent       # out/hookmsg-2026-12-11
ROOT = HERE.parents[1]                        # 仓库根（可移植：不再写盘符）
sys.path.insert(0, str(ROOT / "tools"))
import gx9_patch as P
import gx9_build as B

SRC = ROOT / "out" / "packages" / "GX9_minimal_v153.bin"
VER_BYTE = 0x83F60002
VERSION = (int(sys.argv[sys.argv.index("--version") + 1], 0)
           if "--version" in sys.argv else 0x0174)

data = bytearray(SRC.read_bytes())
prog = P.find_program(data)
raw = data[prog["file_offset"]:prog["file_offset"] + prog["size"]]
aes5 = P._load_aes5()
key = bytes.fromhex(P.KEY_HEX)
plain = bytearray(aes5.cbc(raw, key, bytes.fromhex(prog["iv"]), encrypt=False, rounds=5))
if hashlib.sha256(plain).hexdigest() != prog["sha256"]:
    print("⛔ 源包 program sha256 不符")
    raise SystemExit(1)

off = P.linked(VER_BYTE)
print(f"program version byte {VER_BYTE:#x}: {plain[off]:#04x} -> {VERSION & 0xFF:#04x}")
plain[off] = VERSION & 0xFF

b = (off // 16) * 16
tail = aes5.cbc(bytes(plain[b:]), key, raw[b - 16:b], encrypt=True, rounds=5)
new_raw = raw[:b] + tail

fw = bytearray(data)
rec = prog["rec_at"]
fw[rec + 0x1C:rec + 0x3C] = hashlib.sha256(bytes(plain)).digest()
fw[prog["file_offset"]:prog["file_offset"] + prog["size"]] = new_raw
for o in B.VERSION_OFFSETS:
    struct.pack_into("<H", fw, o, VERSION)
fw[B.SIG_OFF:B.SIG_OFF + B.SIG_LEN] = bytes(B.SIG_LEN)
struct.pack_into("<I", fw, B.CRC_OFF,
                 zlib.crc32(bytes(fw[B.CRC_BODY_OFF:])) & 0xFFFFFFFF)

out = ROOT / "out" / "packages" / f"GX9_restore_v{VERSION:03x}.bin"
out.write_bytes(bytes(fw))
print(f"✅ {out}  ({len(fw):,} B)")
print(f"   sha256 {hashlib.sha256(bytes(fw)).hexdigest()}")
print(f"   program 明文 {hashlib.sha256(bytes(plain)).hexdigest()[:16]}")
print(f"   版本 {VERSION:#06x} / 签名区全 0")
