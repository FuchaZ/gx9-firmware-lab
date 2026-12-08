#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 固件包改造工具（纯离线，绝不接触相机）

在官方 1.5 包上施加 SD 卡 hook 改造，重新签名，产出可刷写的包。

改造内容（见 GX9-地址表-v0.md §6.6.6b）：
  1. program+0x622BAA  官方 P-256 公钥 -> 项目公钥        （64 字节）
  2. program+0x1F905E  bl 0x83F7BF94  -> bl <blob 入口>   （4 字节）
  3. program+0x8D8000  全 0xFF -> loader blob            （按需）
     └ linked 偏移 = 运行时地址 - 0x83E80000

用法：
    python tools/gx9_patch.py plan                 # 只打印将要改什么（不产出）
    python tools/gx9_patch.py build --out pkg.bin  # 造改造包
    python tools/gx9_patch.py build --stage1       # 第一步：只换公钥 + hook，blob 留空
    python tools/gx9_patch.py build --auto --blob out/GX9AUTO.bin
                                     # 自动触发：0x83F79020 -> loader（每次开机）

设计原则（与 NOVA 一致）：
  - 每步先校验前置条件，不符就报错，绝不静默继续
  - 造完立刻用项目公钥验签，验不过就当失败
  - 不写相机、不写 SD 卡；输出只落在 out/packages/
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
AES5_DIR = NOVA_DIR / "installer" / "gx80inst"
PROJ_DIR = NOVA_DIR / "installer" / "project"

# GX9 1.5 官方包（与 gx9_build.py 一致）
PKG_SHA256 = "c08354c91d083d74b274c4884ab4f06d3f72e47ea289ea80c9685f2292f5b801"
MODEL = b"MC282"
KEY_HEX = "27e7c02234c61867935861fe5fb823d0"   # GX9 AES-5 内容密钥（两条独立证据）
KEY_FILE = PROJ_DIR / "keys" / "gx80_custom_p256.json"

# 包格式常量（与 fw15_extract.py 一致）
HEADER_LEN = 512
DIR_OFF = 0x2EC
DIR_ENTRY = 0x5C
COUNT_OFF = 0x2E8
CRC_OFF = 0x40
CRC_BODY_OFF = 0x200
SIG_OFF = 0x220
SIG_LEN = 64
VERSION_OFFSETS = (0x1C, 0x2BC)

# ---- program 的 linked 基址 ----
PROGRAM_LINKED = 0x03E80000        # linked；运行时 = linked + 0x80000000
PROGRAM_RUNTIME = 0x83E80000

# ---- 改造点（运行时地址 -> linked 偏移）----
SITE_PUBKEY_RT   = 0x84622BAA      # 官方 P-256 公钥
SITE_PUBKEY_ALIGN = 0x84622BAA     # 原值（用于校验）
SITE_HOOK_RT      = 0x83F7905E     # cube 模式：bl 0x83F7BF94（三键路径）
SITE_HOOK_OLD     = bytes.fromhex("02f099ff")
SITE_HOOK_RT_AUTO = 0x83F79020     # auto 模式：bl 0x841B5DBC（每次开机）
SITE_HOOK_OLD_AUTO = bytes.fromhex("3cf2ccfe")

# ---- ldrhook 模式：0x8407D030 = bl 0x8407C8EE（事件回调，非启动早期路径）----
# 2026-12-08 与另一路线互证：该 bl 位于回调 0x8407CF78 内，postboot1 交换漏斗同源。
# 原函数必须执行（返回事件码），loader 收尾要尾调用它，不能 pop pc 跳过。
SITE_LDRHOOK_RT   = 0x8407D030
SITE_LDRHOOK_OLD  = bytes.fromhex("fff75dfc")
SITE_LDRHOOK_ORIG = 0x8407C8EE

SITE_BLOB_RT      = 0x84758000     # loader blob 区（608 KiB 全 FF）
BLOB_MAX         = 0x000A0000      # 608 KiB

# ---- auto-stage1：把 0x83F79020 的 bl 改成「等价转发桩」----
# 与 SITE_BLOB_RT 错开 4 KiB，互不覆盖（见 out/analysis-auto-trigger.md）
SITE_AUTO_STUB_RT = 0x84759000     # 转发桩落点（Thumb）
SITE_AUTO_ORIG_RT = 0x841B5DBC     # 被替换的原函数（键状态初始化包装）
AUTO_STUB_MAX     = 0x100          # 桩上限，防写穿到日志/后续区


def linked(rt: int) -> int:
    """运行时地址 -> program 内偏移。"""
    return rt - PROGRAM_RUNTIME


def _load_aes5():
    if not AES5_DIR.is_dir():
        raise SystemExit(f"找不到 aes5 模块：{AES5_DIR}")
    sys.path.insert(0, str(AES5_DIR))
    import aes5  # noqa: E402
    if not aes5.selftest():
        raise SystemExit("⛔ aes5 自检失败（NIST 向量不符），拒绝继续")
    return aes5


def _load_sign():
    sys.path.insert(0, str(PROJ_DIR))
    import gx80_sign  # noqa: E402
    return gx80_sign


def check_official(data: bytes) -> None:
    got = hashlib.sha256(data).hexdigest()
    if got != PKG_SHA256:
        raise SystemExit(f"⛔ 不是官方 1.5 包\n   sha256 = {got}\n   期望   = {PKG_SHA256}")
    if data[:4] != b"UPD\0":
        raise SystemExit("⛔ 不是 UPD 包")
    if data[0x0C:0x0C + len(MODEL)] != MODEL:
        raise SystemExit("⛔ 型号不是 MC282")


def records(data: bytes) -> list[dict]:
    count = struct.unpack_from("<I", data, COUNT_OFF)[0]
    if not 0 < count <= 64:
        raise SystemExit(f"⛔ 目录项数异常：{count}")
    out = []
    for i in range(count):
        at = DIR_OFF + i * DIR_ENTRY
        name, rel, size, dest, flags, sha32, iv16, _res = struct.unpack_from(
            "<12s4I32s16s16s", data, at)
        out.append(dict(index=i, name=name.split(b"\0")[0].decode("ascii"),
                        file_offset=rel + HEADER_LEN, size=size, load_addr=dest,
                        flags=flags, sha256=sha32.hex(), iv=iv16.hex(), rec_at=at))
    return out


def find_program(data: bytes) -> dict:
    for e in records(data):
        if e["name"] == "program":
            if e["flags"] != 3:
                raise SystemExit(f"⛔ program 的 flags 不是 3（实为 {e['flags']}）")
            return e
    raise SystemExit("⛔ 目录里没有 program 组件")


def build(data: bytes, blob: bytes | None, stage1: bool, prov: dict,
          site_rt: int = SITE_HOOK_RT,
          site_old: bytes = SITE_HOOK_OLD,
          auto_stub: bool = False,
          ldr_stub: bool = False) -> bytes:
    """造改造包。返回带签名的完整包字节。

    ldr_stub=True：把 site_rt 指向「等价转发桩」（push {r4,lr} / bl 原函数 / pop {r4,pc}），
                   不读卡，只验证这条 bl 被改后系统仍正常工作。
    """
    aes5 = _load_aes5()
    gs = _load_sign()
    key = bytes.fromhex(KEY_HEX)

    prog = find_program(data)
    raw = data[prog["file_offset"]:prog["file_offset"] + prog["size"]]
    if len(raw) != prog["size"]:
        raise SystemExit("⛔ program 读取长度不符")

    plain = aes5.cbc(raw, key, bytes.fromhex(prog["iv"]), encrypt=False, rounds=5)
    if hashlib.sha256(plain).hexdigest() != prog["sha256"]:
        raise SystemExit("⛔ program 解密后 SHA-256 与目录不符 —— 解密参数有问题")

    # ---- 构造补丁 ----
    patches: list[tuple[int, bytes, str]] = []

    # 1) 换公钥
    pub_le = bytes.fromhex(prov["public_key_le"])
    if len(pub_le) != 64:
        raise SystemExit(f"⛔ 项目公钥长度 {len(pub_le)} != 64")
    off = linked(SITE_PUBKEY_RT)
    old_pub = plain[off:off + 64]
    if old_pub == pub_le:
        raise SystemExit("⛔ 公钥已经是项目公钥了，无需改造")
    patches.append((off, pub_le, f"pubkey @ program+{off:#x}"))

    # 2) 改 hook 的那条 bl
    off_hook = linked(site_rt)
    if plain[off_hook:off_hook + 4] != site_old:
        raise SystemExit(
            f"⛔ hook 站点原字节不符：实得 {plain[off_hook:off_hook+4].hex()}"
            f"（期望 {site_old.hex()}）@ program+{off_hook:#x}")

    if ldr_stub:
        # ldrhook 第一步：不读卡，只把 site_rt 重定向到「等价转发桩」。
        # 桩必须调用原函数 0x8407C8EE（返回值是事件码），不能 bx lr 跳过。
        off_as = linked(SITE_AUTO_STUB_RT)
        prev = plain[off_as:off_as + 4]
        if prev != b"\xff" * 4:
            raise SystemExit(
                f"⛔ 转发桩区不是全 FF（前 4 字节 {prev.hex()}）@ program+{off_as:#x}")
        stub = bytearray(b"\x10\xb5")                                   # push {r4, lr}
        stub += make_bl(SITE_AUTO_STUB_RT + 2, SITE_LDRHOOK_ORIG | 1)   # bl 0x8407C8EE
        stub += b"\x10\xbd"                                             # pop {r4, pc}
        if _decode_bl(SITE_AUTO_STUB_RT + 2, bytes(stub[2:6])) != (SITE_LDRHOOK_ORIG & ~1):
            raise SystemExit("⛔ ldrhook 转发桩 bl 编码往返自检失败")
        patches.append((off_as, bytes(stub), f"ldrhook 转发桩 @ program+{off_as:#x}"))
        target = SITE_AUTO_STUB_RT | 1
        print(f"   [ldrhook-stub] 桩 {len(stub)} B @ {SITE_AUTO_STUB_RT:#x}: {stub.hex()}")
        print(f"       push {{r4,lr}} / bl {SITE_LDRHOOK_ORIG:#x} / pop {{r4,pc}}")
    elif stage1:
        # 第一步：hook 指向一段「立即返回」的空实现，放在 blob 区最前面
        # 这样验证了「改包能刷进去、能启动」，而 blob 主体还是空的。
        off_blob = linked(SITE_BLOB_RT)
        # Thumb: bx lr -> 70 47
        stub = bytes.fromhex("7047") + b"\x00\x00"
        patches.append((off_blob, stub, f"null blob @ program+{off_blob:#x}"))
        target = SITE_BLOB_RT | 1
        print(f"   [stage1] null blob: bx lr @ {SITE_BLOB_RT:#x}")
    else:
        if blob is None:
            raise SystemExit("⛔ 非 stage1 必须提供 blob")
        if len(blob) > BLOB_MAX:
            raise SystemExit(f"⛔ blob 太大：{len(blob):,} > {BLOB_MAX:,}")
        off_blob = linked(SITE_BLOB_RT)
        cur = plain[off_blob:off_blob + len(blob)]
        if cur != b"\xff" * len(blob):
            raise SystemExit(f"⛔ blob 区不是全 FF（前 16 字节 {cur[:16].hex()}）")
        patches.append((off_blob, bytes(blob), f"loader blob @ program+{off_blob:#x}"))
        target = SITE_BLOB_RT | 1

    # 2b) auto-stage1：把 0x83F79020 的 bl 改成「等价转发桩」
    #     桩 = push {r4,lr} / bl 0x841B5DBC / pop {r4,pc}，行为与原样完全等价。
    #     它只验证「开机路径能被重定向到镜像尾部未用区、并正常返回」，
    #     不改变任何功能——真正的 auto loader 等这步通过再刷。
    if auto_stub:
        if site_rt != SITE_HOOK_RT:
            raise SystemExit("⛔ --auto-stub 与 --auto 互斥（前者保留 cube 站点）")
        if _decode_bl(SITE_HOOK_RT_AUTO, SITE_HOOK_OLD_AUTO) != (SITE_AUTO_ORIG_RT & ~1):
            raise SystemExit("⛔ 0x83F79020 的原 bl 目标不是 0x841B5DBC")
        off_as = linked(SITE_AUTO_STUB_RT)
        prev = plain[off_as:off_as + 4]
        if prev != b"\xff" * 4:
            raise SystemExit(
                f"⛔ 转发桩区不是全 FF（前 4 字节 {prev.hex()}）@ program+{off_as:#x}")
        stub = bytearray(b"\x10\xb5")                                  # push {r4, lr}
        bl_at = SITE_AUTO_STUB_RT + 2                                  # bl 的实际地址
        stub += make_bl(bl_at, SITE_AUTO_ORIG_RT | 1)                   # bl 0x841B5DBC
        stub += b"\x10\xbd"                                            # pop {r4, pc}
        if len(stub) > AUTO_STUB_MAX:
            raise SystemExit(f"⛔ 转发桩超长：{len(stub)} > {AUTO_STUB_MAX}")
        if _decode_bl(SITE_AUTO_STUB_RT + 2, bytes(stub[2:6])) != (SITE_AUTO_ORIG_RT & ~1):
            raise SystemExit("⛔ 桩内 bl 编码往返自检失败")
        patches.append((off_as, bytes(stub), f"auto 转发桩 @ program+{off_as:#x}"))
        print(f"   [auto-stub] 桩 {len(stub)} B @ {SITE_AUTO_STUB_RT:#x}: {stub.hex()}")
        print(f"       push {{r4,lr}} / bl {SITE_AUTO_ORIG_RT:#x} / pop {{r4,pc}}")

        off_ah = linked(SITE_HOOK_RT_AUTO)
        if plain[off_ah:off_ah + 4] != SITE_HOOK_OLD_AUTO:
            raise SystemExit(
                f"⛔ 0x83F79020 原字节不符：实得 {plain[off_ah:off_ah+4].hex()}"
                f"（期望 {SITE_HOOK_OLD_AUTO.hex()}）@ program+{off_ah:#x}")
        new_bl_auto = make_bl(SITE_HOOK_RT_AUTO, SITE_AUTO_STUB_RT | 1)
        if _decode_bl(SITE_HOOK_RT_AUTO, new_bl_auto) != SITE_AUTO_STUB_RT:
            raise SystemExit("⛔ auto BL 编码往返自检失败")
        patches.append((off_ah, new_bl_auto, f"auto hook @ {SITE_HOOK_RT_AUTO:#x}"))
        print(f"   [auto-stub] hook {SITE_HOOK_RT_AUTO:#x}: "
              f"{SITE_HOOK_OLD_AUTO.hex()} -> {new_bl_auto.hex()}")

    # 3) 生成新的 bl 指令（Thumb-2，从 SITE_HOOK_RT 跳到 target）
    new_bl = make_bl(site_rt, target)
    if _decode_bl(site_rt, new_bl) != (target & ~1):
        raise SystemExit("⛔ BL 编码往返自检失败")
    patches.append((off_hook, new_bl, f"hook bl @ {site_rt:#x} -> {target:#x}"))
    print(f"   hook @ {site_rt:#x}: {site_old.hex()} -> {new_bl.hex()}  (跳 {target:#x})")
    for off_, newb, note in patches:
        print(f"   {note}")
        print(f"      原  {plain[off_:off_ + min(len(newb), 16)].hex()}")
        print(f"      新  {newb[:16].hex()}")

    # ---- 应用补丁 ----
    new_plain = bytearray(plain)
    first = len(plain)
    for off_, nb, _n in patches:
        new_plain[off_:off_ + len(nb)] = nb
        first = min(first, off_)
    new_plain = bytes(new_plain)

    # ---- 回写包：目录 SHA256 + 重新加密（只从首个改动块开始）----
    fw = bytearray(data)
    rec = prog["rec_at"]
    fw[rec + 0x1C:rec + 0x3C] = hashlib.sha256(new_plain).digest()

    b = (first // 16) * 16
    if b == 0:
        new_raw = aes5.cbc(new_plain, key, bytes.fromhex(prog["iv"]), encrypt=True, rounds=5)
    else:
        tail = aes5.cbc(new_plain[b:], key, raw[b - 16:b], encrypt=True, rounds=5)
        new_raw = raw[:b] + tail
    if len(new_raw) != prog["size"]:
        raise SystemExit("⛔ 重加密长度不符")
    fw[prog["file_offset"]:prog["file_offset"] + prog["size"]] = new_raw

    # ---- 版本号 +1（否则 updater 认为「不更新」）----
    for off_v in VERSION_OFFSETS:
        old = struct.unpack_from("<H", fw, off_v)[0]
        struct.pack_into("<H", fw, off_v, old + 1)

    # ---- 签名 ----
    kp = json.loads(KEY_FILE.read_text())
    d = int(kp["d"], 16)
    ext = gs.extent(bytes(fw))
    sig = gs.sign(d, ext)
    fw[SIG_OFF:SIG_OFF + SIG_LEN] = sig
    out = bytes(fw)

    if not gs.verify(pub_le, ext, sig):
        raise SystemExit("⛔ 造出的包用项目公钥验签失败")
    struct.pack_into("<I", fw, CRC_OFF, zlib.crc32(bytes(fw[CRC_BODY_OFF:])) & 0xFFFFFFFF)
    return bytes(fw)


def make_bl(from_rt: int, to_rt: int) -> bytes:
    """生成从 from_rt 跳到 to_rt 的 Thumb-2 BL 指令（4 字节）。

    ⚠️ to_rt 若带 bit0（Thumb 标注），跳转算术必须用**偶地址**。
       带 |1 参与相减会得到奇偏移，BL 编码不了。

    ⚠️ 负偏移必须用 25 位**补码**取 I1/I2（bit23/bit22），不能拿绝对值取：
       旧实现用绝对值，负向跳转编出来的 I1/I2 是错的（2026-12-06 由 auto-stub
       自检抓到，本来会跳到目标指令中间 2 字节）。正向跳转不受影响，故历史包无恙。
    """
    to_pc = to_rt & ~1
    off = to_pc - (from_rt + 4)
    if off % 2:
        raise SystemExit(f"⛔ 目标偏移不是 2 的倍数：{off:#x}")
    if not (-0x1000000 <= off <= 0xFFFFFE):
        raise SystemExit(f"⛔ 跳转距离超出 BL 范围：{off:#x}")
    u = off & 0x1FFFFFF                 # 25 位补码；bit0 恒为 0
    s = (u >> 24) & 1
    i1 = (u >> 23) & 1
    i2 = (u >> 22) & 1
    imm10 = (u >> 12) & 0x3FF
    imm11 = (u >> 1) & 0x7FF
    j1 = (1 - i1) ^ s                   # J1 = NOT(I1) XOR S
    j2 = (1 - i2) ^ s                   # J2 = NOT(I2) XOR S
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = 0xD000 | (j1 << 13) | (j2 << 11) | imm11   # bit12=1 -> BL
    return struct.pack("<HH", hw1, hw2)


def _decode_bl(site: int, instr: bytes) -> int | None:
    hw1, hw2 = struct.unpack("<HH", instr)
    if (hw1 & 0xF800) != 0xF000 or (hw2 & 0xD000) != 0xD000:
        return None
    s = (hw1 >> 10) & 1
    j1 = (hw2 >> 13) & 1
    j2 = (hw2 >> 11) & 1
    imm = (s << 24) | ((1 - (j1 ^ s)) << 23) | ((1 - (j2 ^ s)) << 22) | \
          ((hw1 & 0x3FF) << 12) | ((hw2 & 0x7FF) << 1)
    if imm & (1 << 24):
        imm -= 1 << 25
    return site + 4 + imm


def cmd_plan(auto: bool = False, ldrhook: bool = False) -> int:
    if ldrhook:
        site_rt, site_old = SITE_LDRHOOK_RT, SITE_LDRHOOK_OLD
        site_label = "ldrhook（0x8407D030 = bl 0x8407C8EE，事件回调）"
    elif auto:
        site_rt, site_old = SITE_HOOK_RT_AUTO, SITE_HOOK_OLD_AUTO
        site_label = "auto（每次开机）"
    else:
        site_rt, site_old = SITE_HOOK_RT, SITE_HOOK_OLD
        site_label = "cube（三键触发）"
    data = PKG.read_bytes()
    check_official(data)
    prog = find_program(data)
    print("=== 改造计划（不产出）===")
    print(f"  模式      {site_label}")
    print(f"  官方包      {len(data):,} B  sha256 一致 ✅")
    print(f"  program     包内 {prog['file_offset']:#x}  {prog['size']:,} B  flags={prog['flags']}")
    print()
    print(f"  1) 公钥    program+{linked(SITE_PUBKEY_RT):#x}  (运行时 {SITE_PUBKEY_RT:#x})  64 B")
    print(f"  2) hook    program+{linked(site_rt):#x}  (运行时 {site_rt:#x})  4 B")
    print(f"     原 {site_old.hex()}  目标 {_decode_bl(site_rt, site_old):#x}")
    print(f"  3) blob    program+{linked(SITE_BLOB_RT):#x}  (运行时 {SITE_BLOB_RT:#x})  ≤{BLOB_MAX:,} B")
    print()
    # 验证 make_bl 往返（BL 编码只承载偶地址；|1 是调用约定里的 Thumb 位，不参与跳转）
    test = make_bl(site_rt, SITE_BLOB_RT | 1)
    dec = _decode_bl(site_rt, test)
    ok = dec == (SITE_BLOB_RT & ~1)
    print(f"  bl 编码自检：{test.hex()} 解出 {dec:#x}"
          f"（期望 {SITE_BLOB_RT & ~1:#x}）  {'✅' if ok else '❌'}")
    return 0 if ok else 1


def cmd_build(out: str, stage1: bool, blob_path: str | None,
              auto: bool = False, auto_stub: bool = False,
              ldrhook: bool = False) -> int:
    if ldrhook:
        site_rt, site_old = SITE_LDRHOOK_RT, SITE_LDRHOOK_OLD
    elif auto:
        site_rt, site_old = SITE_HOOK_RT_AUTO, SITE_HOOK_OLD_AUTO
    else:
        site_rt, site_old = SITE_HOOK_RT, SITE_HOOK_OLD
    data = PKG.read_bytes()
    check_official(data)
    prov = json.loads((PROJ_DIR / "targets.json").read_text()) if (PROJ_DIR / "targets.json").exists() else {}
    # 项目公钥直接从 key 文件推（NOVA 的 targets.json 里存的是小写 hex）
    kp = json.loads(KEY_FILE.read_text())
    # 从私钥 d 推公钥（NOVA 的 gx80_sign.pub_le 就是这个）
    gs = _load_sign()
    pub_le = gs.pub_le(int(kp["d"], 16)).hex()
    if len(bytes.fromhex(pub_le)) != 64:
        raise SystemExit(f"⛔ 推出的公钥长度异常：{pub_le}")
    prov["public_key_le"] = pub_le
    print(f"   项目公钥 {pub_le[:32]}...{pub_le[-8:]}")

    blob = None
    if blob_path:
        blob = Path(blob_path).read_bytes()

    mode_label = ("auto-stage1（等价转发桩）" if auto_stub
                  else ("ldrhook-stage1（等价转发桩）" if (ldrhook and stage1)
                        else ("ldrhook" if ldrhook else ("auto" if auto else "cube"))))
    print(f"=== 造包（{'stage1' if stage1 else '完整'}，{mode_label} 模式）===")
    fw = build(data, blob, stage1, prov, site_rt, site_old, auto_stub,
               ldrhook and stage1)
    outp = Path(out)
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_bytes(fw)
    print()
    print(f"✅ 产出 {outp}  {len(fw):,} B")
    print(f"   sha256 {hashlib.sha256(fw).hexdigest()}")
    return 0


def main() -> int:
    if len(sys.argv) < 2:
        print(__doc__)
        return 1
    cmd = sys.argv[1]
    auto = "--auto" in sys.argv
    auto_stub = "--auto-stub" in sys.argv
    ldrhook = "--ldrhook" in sys.argv
    if sum([auto, auto_stub, ldrhook]) > 1:
        print("⛔ --auto / --auto-stub / --ldrhook 三者互斥")
        return 1
    if cmd == "plan":
        return cmd_plan(auto, ldrhook)
    if cmd == "build":
        stage1 = "--stage1" in sys.argv
        if ldrhook:
            out = ("out/packages/GX9_ldrhook_stage1.bin" if stage1
                   else "out/packages/GX9_ldrhook.bin")
        elif auto_stub:
            out = "out/packages/GX9_auto_stage1.bin"
        elif auto:
            out = "out/packages/GX9_auto.bin"
        else:
            out = "out/packages/GX9_custom.bin"
        blob = None
        if "--blob" in sys.argv:
            blob = sys.argv[sys.argv.index("--blob") + 1]
        if "--out" in sys.argv:
            out = sys.argv[sys.argv.index("--out") + 1]
        return cmd_build(out, stage1, blob, auto, auto_stub, ldrhook)
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
