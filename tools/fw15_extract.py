#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 官方固件 1.5 · 全组件解密（纯离线，不碰相机）

输入：firmware/GX9__V15.bin（官方 UPD 包，SHA-256 见下）
输出：out/fw15/<组件名>.bin（每个明文组件一个文件）

    expected sha256(GX9__V15.bin) =
      c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801

用法：
    python tools/fw15_extract.py               # 解全部
    python tools/fw15_extract.py program       # 只解某些组件
    python tools/fw15_extract.py --list        # 只列目录不解密

原理（全部来自 NOVA 的 installer/gx80inst/rebuild.py::records）：
  - UPD 目录在 0x2A0，项数在 0x2E8，每项 0x5C 字节
  - 每项布局 "<12s4I32s16s16s" = name, rel_off, size, dest, flags, sha32, iv16, reserved
  - 组件文件偏移 = rel_off + 512
  - flags==3 → 5 轮 AES-128-CBC 解密，IV 取该项的 iv16
  - flags==2 → 明文存储
  - 解密后用目录里签过名的 sha32 自校验；不匹配即报错，绝不静默接受

AES key 来源（2026-12-05 定位，两条独立证据）：
  program+0x8d02c4 = 27e7c02234c61867935861fe5fb823d0
  在 out/mem/main_83e80000_00980000.bin 中逐字节存在；
  SHA-256 与上游 flickering-star/lumix-firmware-research 记录的指纹一致。
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "firmware" / "GX9__V15.bin"
OUT = ROOT / "out" / "fw15"
AES5_DIR = ROOT / ".nova-src" / "installer" / "gx80inst"

KEY_HEX = "27e7c02234c61867935861fe5fb823d0"
PKG_SHA256 = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801"
MAGIC = b"UPD\0"
MODEL = b"MC282"

# 目录 -> 运行时加载基址。只列已验证的；未验证的写 None 并在 --list 中标注。
KNOWN_BASE = {
    "program": 0x83E80000,
    "postboot1": 0x847F0000,   # postboot1.bin[:0x10000] 与 dump 尾部逐字节相同（实测）
}


def _load_aes5():
    if not AES5_DIR.is_dir():
        raise SystemExit(f"找不到 NOVA 解密模块：{AES5_DIR}")
    sys.path.insert(0, str(AES5_DIR))
    import aes5  # noqa: E402
    if not aes5.selftest():
        raise SystemExit("aes5 自检失败（NIST 向量不符），拒绝继续")
    return aes5


def records(data: bytes) -> list[dict]:
    """解析 UPD 目录，附带完整性检查。"""
    if data[:4] != MAGIC:
        raise SystemExit("不是 UPD 包（magic 不符）")
    if data[0x0C:0x0C + len(MODEL)] != MODEL:
        raise SystemExit(f"型号不是 {MODEL.decode()}（这是别的机型的包）")
    count = struct.unpack_from("<I", data, 0x2E8)[0]
    if not 0 < count <= 64:
        raise SystemExit(f"目录项数异常：{count}")
    out = []
    for i in range(count):
        at = 0x2EC + i * 0x5C
        name, rel, size, dest, flags, sha32, iv16, _res = struct.unpack_from(
            "<12s4I32s16s16s", data, at)
        out.append(dict(
            index=i,
            name=name.split(b"\0")[0].decode("ascii"),
            file_offset=rel + 512,
            size=size,
            load_addr=dest,
            flags=flags,
            sha256=sha32.hex(),
            iv=iv16.hex(),
        ))
    return out


def main() -> int:
    if not PKG.is_file():
        raise SystemExit(f"找不到官方包：{PKG}\n"
                         f"  下载：https://av.jpn.support.panasonic.com/support/share2/eww/com/dsc/fts/zip/GX9__V15.zip")
    data = PKG.read_bytes()

    digest = hashlib.sha256(data).hexdigest()
    print(f"包：{PKG.name}  {len(data):,} B")
    print(f"sha256 = {digest}")
    if digest != PKG_SHA256:
        print(f"⚠️  与预期不符（预期 {PKG_SHA256}）")
        print("    继续与否由你决定：这里只警告，不阻断（可能是新版本包）")
    else:
        print("✅ sha256 与官方记录一致")

    ents = records(data)
    print(f"目录：{len(ents)} 项\n")

    want = [a for a in sys.argv[1:] if not a.startswith("-")]
    listing = "--list" in sys.argv
    if listing:
        print(f"{'#':>2} {'name':<14} {'size':>11} {'flags':>5} {'load':>10}  base")
        for e in ents:
            base = KNOWN_BASE.get(e["name"])
            print(f"{e['index']:>2} {e['name']:<14} {e['size']:>11,} {e['flags']:>5} "
                  f"{e['load_addr']:>10,}  {f'{base:#010x}' if base else '-'}")
        return 0

    aes5 = _load_aes5()
    key = bytes.fromhex(KEY_HEX)
    OUT.mkdir(parents=True, exist_ok=True)

    ok = bad = skipped = 0
    for e in ents:
        name = e["name"]
        if want and name not in want:
            continue
        if e["size"] == 0:
            print(f"  [--] {name:14} 空组件（占位）")
            skipped += 1
            continue
        raw = data[e["file_offset"]:e["file_offset"] + e["size"]]
        if len(raw) != e["size"]:
            print(f"  [!!] {name:14} 读取长度不符")
            bad += 1
            continue

        if e["flags"] == 3:
            plain = aes5.cbc(raw, key, bytes.fromhex(e["iv"]), encrypt=False, rounds=5)
        elif e["flags"] == 2:
            plain = raw
        else:
            print(f"  [??] {name:14} 未知 flags={e['flags']}")
            bad += 1
            continue

        # 用目录里签过名的 SHA-256 校验 —— 这是唯一可信的判据
        got = hashlib.sha256(plain).hexdigest()
        good = got == e["sha256"]
        if good:
            (OUT / (name + ".bin")).write_bytes(plain)
            ok += 1
        else:
            bad += 1
        base = KNOWN_BASE.get(name)
        print(f"  {'OK ' if good else 'BAD'} {name:14} {e['size']:>11,}  "
              f"{plain[:4].hex()}  {f'base={base:#010x}' if base else ''}")

    print(f"\n解密 {ok} 成功，{bad} 失败，{skipped} 跳过（空组件）")
    if bad:
        print("⚠️ 有组件校验失败：不要使用这些输出")
        return 1
    print(f"产物目录：{OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
