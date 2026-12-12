"""造「完全官方原样 + 版本号抬高 + 项目签名」包。

内容区（program）与官方 firmware/GX9__V15.bin 逐字节相同；只改：
  - 包头版本字 0x1C / 0x2BC
  - 64 B 签名（项目私钥）
  - 包头 CRC32

刷入后相机 program 回到官方原样，flash 公钥变回官方公钥。
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
import gx9_build as B

VERSION = int(sys.argv[sys.argv.index("--version") + 1], 0) if "--version" in sys.argv else 0x0175

data = bytearray(B.PKG.read_bytes())
B.check_official(data)
print(f"官方包 {len(data):,} B  sha256 {hashlib.sha256(data).hexdigest()[:16]}")
print(f"原版本字 {[hex(struct.unpack_from('<H', data, o)[0]) for o in B.VERSION_OFFSETS]}")

for off in B.VERSION_OFFSETS:
    struct.pack_into("<H", data, off, VERSION)

gs = B._load_sign()
kp = json.loads(B.KEY_FILE.read_text())
d = int(kp["d"], 16)
ext = gs.extent(data)
sig = gs.sign(d, ext)
data[B.SIG_OFF:B.SIG_OFF + B.SIG_LEN] = sig
struct.pack_into("<I", data, B.CRC_OFF, zlib.crc32(bytes(data[B.CRC_BODY_OFF:])) & 0xFFFFFFFF)

out = ROOT / "out" / "packages" / f"GX9_official_v{VERSION:03x}.bin"
out.write_bytes(bytes(data))

official = B.PKG.read_bytes()
diff = [i for i in range(len(official)) if official[i] != data[i]]
print(f"\n版本字 -> {[hex(struct.unpack_from('<H', data, o)[0]) for o in B.VERSION_OFFSETS]}")
print(f"与官方差异字节: {len(diff)}（应只含 2 处版本字 + 64 B 签名 + 4 B CRC = 70）")
print(f"验签(项目公钥): {B.verify_with_key(bytes(data), B._pub())}")
print(f"✅ {out}  ({len(data):,} B)")
print(f"   sha256 {hashlib.sha256(bytes(data)).hexdigest()}")
