"""造 GX9_hookmsg 包：把媒体消息循环的 msg_get 站点换成读卡 loader。

钩子站点 0x8407CF9A（原 `bl 0x841BD448`，每轮消息都执行一次）。
loader 尾调 0x841BD448，语义不变；内部带幂等门，成功后不再重复读卡。
"""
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

BLOB_PATH = ROOT / "out" / "hookmsg-2026-12-11" / "GX9HOOKMSG.BIN"
HOOK = 0x8407CF9A
BLOB_BASE = 0x84758000
VER_BYTE = 0x83F60002
VERSION = (int(sys.argv[sys.argv.index("--version") + 1], 0)
           if "--version" in sys.argv else 0x0173)

blob = BLOB_PATH.read_bytes()
print(f"blob {len(blob)} B = {len(blob):#x}")

data = bytearray(B.PKG.read_bytes())
B.check_official(data)
prog = P.find_program(data)
raw = data[prog["file_offset"]:prog["file_offset"] + prog["size"]]
aes5 = P._load_aes5()
key = bytes.fromhex(P.KEY_HEX)
plain = bytearray(aes5.cbc(raw, key, bytes.fromhex(prog["iv"]), encrypt=False, rounds=5))
if hashlib.sha256(plain).hexdigest() != prog["sha256"]:
    print("⛔ program 解密后 SHA-256 不符")
    raise SystemExit(1)

hook_new = P.make_bl(HOOK, BLOB_BASE)
print(f"hook {HOOK:#x}: {hook_new.hex()}")
old = plain[P.linked(HOOK):P.linked(HOOK) + 4]
print(f"原字节: {bytes(old).hex()}")

# 期望 hook 反解回 0x84758000
hook_chk = P.decode_bl(HOOK, hook_new) if hasattr(P, "decode_bl") else None
if hook_chk is not None:
    print(f"hook 反解目标: {hook_chk:#x}")
    if hook_chk != BLOB_BASE:
        print("⛔ hook 反解不符")
        raise SystemExit(1)

# blob 区必须原本是空白（0xFF）或可覆盖
blob_off = P.linked(BLOB_BASE)
region = bytes(plain[blob_off:blob_off + len(blob)])
print(f"原 blob 区前 16 B: {region[:16].hex()}")
if any(x not in (0xFF, 0x00) for x in region):
    print("⛔ blob 区非空白，需人工确认")
    raise SystemExit(1)

patches = [
    (P.linked(HOOK), hook_new, "hook bl"),
    (blob_off, blob, f"loader blob {len(blob)} B"),
    (P.linked(VER_BYTE), bytes([VERSION & 0xFF]), "version byte"),
]
for off, nb, _note in patches:
    plain[off:off + len(nb)] = nb

first = min(off for off, _nb, _n in patches)
b = (first // 16) * 16
if b == 0:
    new_raw = aes5.cbc(bytes(plain), key, bytes.fromhex(prog["iv"]), encrypt=True, rounds=5)
else:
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

out = ROOT / "out" / "packages" / f"GX9_hookmsg_v{VERSION:03x}.bin"
out.parent.mkdir(parents=True, exist_ok=True)
out.write_bytes(bytes(fw))
print(f"✅ {out}  ({len(fw):,} B)")
print(f"   sha256 {hashlib.sha256(bytes(fw)).hexdigest()}")
print(f"   program 明文 sha256 {hashlib.sha256(bytes(plain)).hexdigest()[:16]}")
print(f"   版本 {VERSION:#06x} / 签名区全 0 / blob {len(blob)} B @ {BLOB_BASE:#x}")
