#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
通用 Panasonic Lumix UPD 解包（encMode=3，5 轮 AES-128-CBC）—— 纯离线，不碰相机

用途：把任意机型的官方 UPD 包按目录逐项解密成明文组件，
      **逐项用目录里签过名的 SHA-256 自校验**，任何一项不符即判 BAD 并报错。
      这样姊妹机型（G80/G81/G85、GX80/GX85/GX7M2 …）的固件可以拿来与本机 GX9 做同口径对比。

用法：
    py tools/lumix_unpack.py --list <UPD.bin>
    py tools/lumix_unpack.py <UPD.bin> <输出目录> --key <32-hex>
    py tools/lumix_unpack.py <UPD.bin> <输出目录>            # 按机型字自动查表

机型字 → 密钥（均为已公开、可复核的来源）：
    MC282  GX9                      27e7c02234c61867935861fe5fb823d0
                                     （本仓库 tools/fw15_extract.py 定位，见其文件头）
    MC262  GX80 / GX85 / GX7 Mark II 83fb5ef0c369cfa8961284c73fc82090
                                     （frxncyyy/nova: installer/gx80inst/rebuild.py）
    MC361  G80 / G81 / G85          786359d3cd00985aee2f1a6d54249ab0
                                     （iampaulc/open-camera-firmware: keys.json）
    GM1 / GM5                        350481b566d22d5b89dc46775e644622
                                     （同上 keys.json；也是 NOVA aes5.py 的 KAT 向量）

原理（与 tools/fw15_extract.py 同源）：
  - UPD 目录在 0x2EC，项数在 0x2E8，每项 0x5C 字节
  - 每项布局 "<12s4I32s16s16s" = name, rel_off, size, dest, flags, sha32, iv16, reserved
  - 组件文件偏移 = rel_off + 512
  - flags==3 → 5 轮 AES-128-CBC（IV 取该项 iv16）；flags==2 → 明文
  - 校验判据只有一条：sha256(plain) == 目录里的 sha32

依赖：.nova-src/installer/gx80inst/aes5.py（NOVA 的纯 Python 5 轮 AES 实现）
"""
from __future__ import annotations

import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
AES5_DIR = ROOT / ".nova-src" / "installer" / "gx80inst"

# 已公开、可复核的机型密钥（见文件头出处）
MODEL_KEYS = {
    "MC282": ("GX9", "27e7c02234c61867935861fe5fb823d0"),
    "MC262": ("GX80 / GX85 / GX7 Mark II", "83fb5ef0c369cfa8961284c73fc82090"),
    "MC361": ("G80 / G81 / G85", "786359d3cd00985aee2f1a6d54249ab0"),
    "GM1": ("GM1", "350481b566d22d5b89dc46775e644622"),
    "GM5": ("GM5", "f630c6cfad87f78031327ba55193fa4c"),
}

MAGIC = b"UPD\0"
ENTRY = struct.Struct("<12s4I32s16s16s")


def records(data: bytes) -> tuple[str, list[dict]]:
    """解析 UPD 目录；返回 (机型字, 目录项列表)。

    机型字在 0x0C，是 NUL 结尾的变长 ASCII（实测 `MC282` / `MC262` / `MC361` / `GX8`），
    不是固定 4 字节——按 4 字节读会把 `MC262` 截成 `MC26`。
    """
    if data[:4] != MAGIC:
        raise SystemExit("不是 UPD 包（magic 不符）")
    raw_model = data[0x0C:0x0C + 16].split(b"\0")[0]
    model = raw_model.decode("ascii", "replace")
    count = struct.unpack_from("<I", data, 0x2E8)[0]
    if not 0 < count <= 128:
        raise SystemExit(f"目录项数异常：{count}")
    ents = []
    for i in range(count):
        name, rel, size, dest, flags, sha32, iv16, _res = ENTRY.unpack_from(data, 0x2EC + i * 0x5C)
        ents.append(dict(
            index=i,
            name=name.split(b"\0")[0].decode("ascii", "replace"),
            file_offset=rel + 512,
            size=size,
            load_addr=dest,
            flags=flags,
            sha256=sha32.hex(),
            iv=iv16.hex(),
        ))
    return model, ents


def load_aes5():
    if not AES5_DIR.is_dir():
        raise SystemExit(f"找不到 NOVA 解密模块：{AES5_DIR}\n"
                         f"  .nova-src/ 是上游 NOVA 的本地克隆（不入库），见 README §10")
    sys.path.insert(0, str(AES5_DIR))
    import aes5  # noqa: E402
    if not aes5.selftest():
        raise SystemExit("aes5 自检失败（NIST 向量不符），拒绝继续")
    return aes5


def resolve_key(model: str, explicit: str | None) -> tuple[str, str]:
    """返回 (key_hex, 来源说明)。"""
    if explicit:
        k = explicit.replace("0x", "").strip().lower()
        if len(k) != 32:
            raise SystemExit("--key 必须是 32 个 hex 字符（16 字节 AES-128）")
        return k, "--key"
    if model in MODEL_KEYS:
        name, k = MODEL_KEYS[model]
        return k, f"内置表（{name}）"
    raise SystemExit(
        f"机型字 {model!r} 不在内置密钥表里。\n"
        f"  已收录：{', '.join(f'{m}={n}' for m, (n, _) in MODEL_KEYS.items())}\n"
        f"  其它机型请显式传 --key <32-hex>"
    )


def main(argv: list[str]) -> int:
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    pkg = Path(args[0])
    if not pkg.is_file():
        raise SystemExit(f"找不到固件包：{pkg}")
    data = pkg.read_bytes()
    model, ents = records(data)
    print(f"包：{pkg.name}  {len(data):,} B  机型字：{model}  目录：{len(ents)} 项")

    if "--list" in argv:
        print(f"{'#':>2} {'name':<14} {'size':>11} {'flags':>5} {'load':>10}")
        for e in ents:
            print(f"{e['index']:>2} {e['name']:<14} {e['size']:>11,} {e['flags']:>5} {e['load_addr']:#010x}")
        return 0

    if len(args) < 2:
        raise SystemExit("缺少输出目录：py tools/lumix_unpack.py <UPD.bin> <输出目录> [--key HEX]")

    explicit = None
    for i, a in enumerate(argv):
        if a == "--key" and i + 1 < len(argv):
            explicit = argv[i + 1]
    key_hex, src = resolve_key(model, explicit)
    key = bytes.fromhex(key_hex)
    print(f"密钥：{key_hex}  （{src}）")

    aes5 = load_aes5()
    outdir = Path(args[1])
    outdir.mkdir(parents=True, exist_ok=True)

    ok = bad = skip = 0
    for e in ents:
        if e["size"] == 0:
            skip += 1
            continue
        raw = data[e["file_offset"]:e["file_offset"] + e["size"]]
        if len(raw) != e["size"]:
            print(f"  [!!] {e['name']:14} 读取长度不符（要 {e['size']}，得 {len(raw)}）")
            bad += 1
            continue
        if e["flags"] == 3:
            plain = aes5.cbc(raw, key, bytes.fromhex(e["iv"]), encrypt=False, rounds=5)
        elif e["flags"] == 2:
            plain = raw
        else:
            print(f"  [??] {e['name']:14} 未知 flags={e['flags']}")
            bad += 1
            continue

        good = hashlib.sha256(plain).hexdigest() == e["sha256"]
        if good:
            (outdir / f"{e['index']:02d}_{e['name']}.bin").write_bytes(plain)
            ok += 1
        else:
            bad += 1
        print(f"  {'OK ' if good else 'BAD'} {e['name']:14} {e['size']:>11,}  "
              f"flg={e['flags']}  {plain[:4].hex()}")

    print(f"\n{model}: OK={ok}  BAD={bad}  跳过(空组件)={skip}")
    if bad:
        print("[warn] 有组件校验失败：不要使用这些输出（通常意味着密钥不对，或包被改过）")
        return 1
    print(f"产物：{outdir}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
