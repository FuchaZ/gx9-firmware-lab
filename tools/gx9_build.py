#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 固件包构建与验证（纯离线，绝不接触相机）

把 NOVA 在 GX80 上验证过的造包流程套用到 GX9 1.5 官方包上，验证三件事：

  1. 能否从官方 1.5 包造出「identical」包（只换签名 + 版本号，内容零改动）
  2. 造出来的包能否通过签名验证（用项目公钥）
  3. 版本号机制在 GX9 上是什么行为

用法：
    python tools/gx9_build.py selftest        # 全量验证（推荐先跑这个）
    python tools/gx9_build.py identical       # 造 identical 包
    python tools/gx9_build.py verify <pkg>    # 验证任意包
    python tools/gx9_build.py version         # 只看版本号相关行为

设计原则（与 NOVA 一致）：
  - 每一步都先校验前置条件，不符就报错，绝不静默继续
  - 造完的包立刻用项目公钥验签，验不过就当失败
  - 不写任何相机、不写 SD 卡；输出只落在 out/packages/

NOVA 的造包流程（installer/gx80inst/package.py::build_package）：
  official = 官方包（必须 SHA-256 完全一致）
  rebuilt  = rebuild(official, patches)     ; 按 recipe 改组件
  bump     = header 版本号 +1               ; 让 updater 认为「更新」
  signed   = sign(rebuilt, 项目私钥)         ; ECDSA P-256 + 重算 CRC32
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = ROOT / "firmware" / "GX9__V15.bin"
OUT_DIR = ROOT / "out" / "packages"
NOVA_DIR = ROOT / ".nova-src"

PKG_SHA256 = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801"
KEY_FILE = NOVA_DIR / "installer" / "project" / "keys" / "gx80_custom_p256.json"

# GX9 1.5 官方包的字段（实测）
VERSION_OFFSETS = (0x1C, 0x2BC)   # 与 GX80 同位置
VERSION_OFFICIAL = 0x0151          # ★ 官方包已是 0x0151，不是 0x0150
HEADER_LEN = 512
DIR_OFF = 0x2EC
DIR_ENTRY = 0x5C
COUNT_OFF = 0x2E8
CRC_OFF = 0x40
CRC_BODY_OFF = 0x200
SIG_OFF = 0x220
SIG_LEN = 64
MODEL = b"MC282"


def _load_sign():
    p = NOVA_DIR / "installer" / "project"
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
    import gx80_sign  # noqa: E402
    return gx80_sign


def _load_aes5():
    p = NOVA_DIR / "installer" / "gx80inst"
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
    import aes5  # noqa: E402
    return aes5


def check_official(data: bytes) -> None:
    """官方包必须是逐字节那个官方包，否则一切无意义。"""
    got = hashlib.sha256(data).hexdigest()
    if got != PKG_SHA256:
        raise SystemExit(f"⛔ 不是官方 1.5 包\n   sha256 = {got}\n   期望   = {PKG_SHA256}")
    if data[:4] != b"UPD\0":
        raise SystemExit("⛔ 不是 UPD 包")
    if data[0x0C:0x0C + len(MODEL)] != MODEL:
        raise SystemExit("⛔ 型号不是 MC282")


def describe(data: bytes) -> dict:
    """读出包的客观状态，用于前后对比。"""
    signs = {}
    for name in ("versions", "count", "crc_ok", "sig", "header_sha"):
        pass
    vers = [struct.unpack_from("<H", data, o)[0] for o in VERSION_OFFSETS]
    count = struct.unpack_from("<I", data, COUNT_OFF)[0]
    crc_stored = struct.unpack_from("<I", data, CRC_OFF)[0]
    crc_calc = zlib.crc32(data[CRC_BODY_OFF:]) & 0xFFFFFFFF
    return {
        "version_words": [f"0x{v:04x}" for v in vers],
        "component_count": count,
        "crc_stored": f"0x{crc_stored:08x}",
        "crc_calc": f"0x{crc_calc:08x}",
        "crc_ok": crc_stored == crc_calc,
        "signature": data[SIG_OFF:SIG_OFF + SIG_LEN].hex(),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
    }


def verify_with_key(data: bytes, pub_le: bytes) -> bool:
    gs = _load_sign()
    ext = gs.extent(data)
    return gs.verify(pub_le, ext, data[SIG_OFF:SIG_OFF + SIG_LEN])


def build_identical(data: bytearray, bump: bool = True) -> bytearray:
    """造 identical 包：内容零改动，只改签名（可选再 +1 版本号）。

    对照 NOVA 的 identical：recipe=[]，也就是不加公钥、不加 loader。
    在 GX80 上它的 header 仍然 +1（0x0120 -> 0x0121），否则 updater 会拒。
    """
    fw = bytearray(data)
    if bump:
        for off in VERSION_OFFSETS:
            old = struct.unpack_from("<H", fw, off)[0]
            new = old + 1
            struct.pack_into("<H", fw, off, new)
    gs = _load_sign()
    kp = json.loads(KEY_FILE.read_text())
    d = int(kp["d"], 16)
    ext = gs.extent(fw)
    sig = gs.sign(d, ext)
    fw[SIG_OFF:SIG_OFF + SIG_LEN] = sig
    struct.pack_into("<I", fw, CRC_OFF, zlib.crc32(bytes(fw[CRC_BODY_OFF:])) & 0xFFFFFFFF)
    return fw


def cmd_version() -> int:
    data = PKG.read_bytes()
    check_official(data)
    print("=== GX9 官方 1.5 包的版本号字段 ===")
    for off in VERSION_OFFSETS:
        raw = struct.unpack_from("<H", data, off)[0]
        print(f"  {off:#06x}: 0x{raw:04x}")
    print()
    print("对照 GX80（targets.json）：")
    print("  官方 1.2 包 = 0x0120，项目包 = 0x0121")
    print("  官方 1.3 包 = 0x0130，项目包 = 0x0131")
    print(f"  官方 GX9 1.5 包 = 0x{VERSION_OFFICIAL:04x}")
    print()
    print("⚠️ 注意：GX9 官方包已经是 0x0151，说明厂商自己就用掉了一次 bump。")
    print("   若再 +1 会变成 0x0152。这台相机上装的就是 1.5，updater 会比较「包 > 当前」。")
    return 0


def cmd_identical() -> int:
    data = PKG.read_bytes()
    check_official(data)
    before = describe(data)
    print("=== 造 identical 包 ===")
    print(f"输入 {PKG.name}  {before['size']:,} B")
    print(f"  版本号 {before['version_words']}  CRC ok={before['crc_ok']}")

    for bump, tag in ((True, "bump"), (False, "nobump")):
        fw = build_identical(data, bump=bump)
        after = describe(bytes(fw))
        ok = verify_with_key(bytes(fw), _pub())
        OUT_DIR.mkdir(parents=True, exist_ok=True)
        out = OUT_DIR / f"GX9__V15_identical_{tag}.bin"
        out.write_bytes(bytes(fw))

        # 关键：内容区（除签名+CRC+版本号）必须与官方逐字节相同
        diff = _content_diff(data, bytes(fw))
        print(f"\n  [{tag}] → {out.name}")
        print(f"    版本号 {after['version_words']}   CRC ok={after['crc_ok']}")
        print(f"    验签(项目公钥): {'✅ 通过' if ok else '❌ 失败'}")
        print(f"    内容差异字节数: {diff} {'✅ 仅签名/CRC/版本号' if diff == 0 else '⚠️ 有额外改动'}")
    return 0


def _pub() -> bytes:
    kp = json.loads(KEY_FILE.read_text())
    gs = _load_sign()
    return gs.pub_le(int(kp["d"], 16))


def _content_diff(a: bytes, b: bytes) -> int:
    """排除签名区、CRC 和版本号字节后，比较其余内容。"""
    skip = set(range(SIG_OFF, SIG_OFF + SIG_LEN))
    skip |= set(range(CRC_OFF, CRC_OFF + 4))
    for o in VERSION_OFFSETS:
        skip |= {o, o + 1}
    n = 0
    for i in range(min(len(a), len(b))):
        if i in skip:
            continue
        if a[i] != b[i]:
            n += 1
    return n


def cmd_verify(path: str) -> int:
    p = Path(path)
    if not p.is_file():
        raise SystemExit(f"找不到 {p}")
    data = p.read_bytes()
    info = describe(data)
    print(f"=== 验证 {p.name} ===")
    for k, v in info.items():
        if k == "signature":
            print(f"  {k:16} {v[:32]}…")
        else:
            print(f"  {k:16} {v}")
    ok = verify_with_key(data, _pub())
    print(f"  {'签名(项目公钥)':16} {'✅ 通过' if ok else '❌ 失败'}")
    return 0 if ok and info["crc_ok"] else 1


def cmd_trust() -> int:
    """验证 GX9 updater 的签名信任链（决定「能否装」的根本问题）。

    核心判据：用 program 里那个公钥去验官方包的签名。
    如果能验过，说明它就是厂商签官方包用的那把 → updater 必定信任它，
    换成项目公钥后 updater 就会接受项目签名的包。
    """
    prog = (ROOT / "out" / "fw15" / "program.bin").read_bytes()
    pkg = PKG.read_bytes()
    check_official(pkg)
    gs = _load_sign()

    pub_addr = 0x84622BAA
    linked = pub_addr - 0x80000000
    pub = prog[pub_addr - 0x83E80000:pub_addr - 0x83E80000 + 64]

    print("=" * 70)
    print("GX9 updater 签名信任链")
    print("=" * 70)
    print(f"\n[1] 验签公钥 @ {pub_addr:#010x}（linked {linked:#010x}）")

    ext = gs.extent(pkg)
    sig = pkg[SIG_OFF:SIG_OFF + SIG_LEN]
    ok = gs.verify(pub, ext, sig)
    print(f"[2] 用程序内公钥验官方包签名 → {'✅ 通过' if ok else '❌ 不通过'}")
    if ok:
        print("    ★ 决定性证据：官方包正是用这把私钥签的")
        print("      → updater 必然用它验签")
        print("      → 把该位置换成项目公钥，updater 就会接受项目签名的包")

    desc_addr = pub_addr + 0x96
    ln, ptr = struct.unpack_from("<II", prog, desc_addr - 0x83E80000)
    print(f"\n[3] 描述符 @ {desc_addr:#010x}: len={ln}, ptr={ptr:#010x} "
          f"{'✅' if ln == 64 and ptr == linked else '❌'}")

    print()
    if ok and ln == 64 and ptr == linked:
        print("结论：与 GX80 机制同构。安装路径成立。")
        return 0
    print("结论：机制未确认")
    return 1


def cmd_selftest() -> int:
    print("=" * 70)
    print("GX9 造包链验证（全部离线，不接触相机）")
    print("=" * 70)

    data = PKG.read_bytes()
    check_official(data)
    print(f"\n[1/5] 官方包校验 ✅  {len(data):,} B  sha256 一致")

    aes5 = _load_aes5()
    if not aes5.selftest():
        raise SystemExit("⛔ AES 模块自检失败")
    print("[2/5] AES 编解码自检 ✅")

    gs = _load_sign()
    pub = _pub()
    if not verify_with_key(data, pub):
        print("[3/5] 官方包 + 项目公钥验签 → ❌（预期：官方用厂商私钥签的）")
    else:
        print("[3/5] 官方包 + 项目公钥验签 → ✅（意外：官方包竟能用项目钥验过）")

    # 最快的可用性判据：官方包用它自己的公钥（从 program 里取）能否验过
    print("\n[4/5] 造 identical 包并验签")
    fw = build_identical(data, bump=True)
    ok = verify_with_key(bytes(fw), pub)
    print(f"      造包 + 项目公钥验签 → {'✅ 通过' if ok else '❌ 失败'}")
    diff = _content_diff(data, bytes(fw))
    print(f"      内容差异（排除签名/CRC/版本号）→ {diff} 字节")
    if diff != 0:
        raise SystemExit("⛔ 内容被意外改动")

    print("\n[5/5] 结论")
    if ok:
        print("      ✅ 造包链在 GX9 上成立：能构造合法包并通过项目公钥验签")
    else:
        print("      ❌ 造包链有问题")
        return 1
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    c = sys.argv[1]
    if c == "selftest":
        return cmd_selftest()
    if c == "identical":
        return cmd_identical()
    if c == "verify" and len(sys.argv) > 2:
        return cmd_verify(sys.argv[2])
    if c == "version":
        return cmd_version()
    if c == "trust":
        return cmd_trust()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
