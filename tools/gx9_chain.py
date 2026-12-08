#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 完整链路打包器：loader + trampoline + 载荷 → 单个 blob

背景（见 GX9-地址表-v0.md §2 / §6.6.6b）：

  静态包只改 **A 站点**：0x83F7905E 的 `bl 0x83F7BF94` → `bl 0x84758000`（loader）
  loader 在运行时改 **B 站点**：0x841BAFC0 的 `bl 0x841BA9EC` → `bl 0x84759000`（trampoline）

  这样拔卡后 loader 不运行 → B 站点保持原样 → LUT 功能自然消失（「拔卡即停用」）。
  这是本项目与 GX80「挂载即执行」的等价化处理，且不需要 blob 自校验卡上文件。

布局（B = 0x84758000）：
  B+0x0000  loader          （约 80 B）装配 hook + 填回调槽
  B+0x1000  trampoline      （260 B）  每帧在 builder 之后调 ip_edit
  B+0x1200  演示载荷 ip_edit（2992 B） 把一张反相 LUT 写进 register image

为什么演示载荷也编进固件：本包的目的是**验证链路**（hook → trampoline → ip_edit →
image 被改写）。等画面确认反相后，再把载荷换成「从卡读 .cube」的版本，
届时拔卡即停用的语义才完整。

用法：
    python tools/gx9_chain.py check              # 生成 + 逐段自校验（不写文件）
    python tools/gx9_chain.py emit out/GX9CHAIN.bin
    python tools/gx9_chain.py stage2             # 直接造出可刷的包（含 stage1 兜底）
"""
from __future__ import annotations

import hashlib
import json
import struct
import sys
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

from gx9_tramp import (  # noqa: E402
    TRAMP_BASE, CB_ADDR, HOOK_SITE, build as build_tramp, build_demo_payload,
    DEMO_BASE,
)

# ---------------------------------------------------------------- 常量
BLOB_BASE = 0x84758000          # 静态包把 hook 指到这里（A 站点）
LOAD_ADDR = 0x84760000          # 留给将来的「从卡读载荷」版本

ICACHE_INVAL = 0x843269A0       # ARM 模式：icache + 分支预测器全核失效
DCACHE_CLEAN = 0x84326778       # ARM 模式：dcache clean 到 PoU
ORIG_RETURN = 0x83F7BF94        # A 站点原本调的函数（updater 入口）

HOOK_OLD_WORD = 0xFFF714FD      # 0x841BAFC0 的原指令 `bl 0x841ba9ec`（u32）
HOOK_NEW_WORD = None            # 由 _bl_word() 算出


def _md():
    import capstone  # noqa: PLC0415
    return capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)


def _bl_word(at: int, to: int) -> int:
    """生成 `bl to` 在 at 处的 u32（小端读出的值），并用 capstone 往返验证。"""
    off = to - (at + 4)
    if not (-0x1000000 <= off <= 0xFFFFFE) or off % 2:
        raise SystemExit(f"⛔ bl 偏移不合法：{off:#x}")
    a25 = off & 0x1FFFFFF
    s = (a25 >> 24) & 1
    i1 = (a25 >> 23) & 1
    i2 = (a25 >> 22) & 1
    imm10 = (a25 >> 12) & 0x3FF
    imm11 = (a25 >> 1) & 0x7FF
    j1 = 1 - (i1 ^ s)
    j2 = 1 - (i2 ^ s)
    raw = struct.pack("<HH", 0xF000 | (s << 10) | imm10,
                      0xD000 | (j1 << 13) | (j2 << 11) | imm11)
    got = next(_md().disasm(raw, at), None)
    if got is None or got.op_str.strip().lstrip("#") != hex(to):
        raise SystemExit(f"⛔ bl 编码往返失败：{raw.hex()} -> {got.op_str if got else '?'}")
    return struct.unpack("<I", raw)[0]


HOOK_NEW_WORD = _bl_word(HOOK_SITE, TRAMP_BASE)


# ---------------------------------------------------------------- loader 汇编
def build_loader(cb_target: int) -> tuple[bytes, list[str], int]:
    """生成装配器：装 hook + 填回调槽 + 刷 cache，最后**尾调用原函数**。

    cb_target = 回调地址（载荷入口，Thumb 位已置）。

    重要（行为保持）：A 站点原指令是 `bl 0x83F7BF94`（updater 检查入口）。
    loader 必须在装完东西后**尾调用**它，这样原函数执行完 `bx lr` 会回到
    `0x83F79062`（A 站点的返回地址），后续 `bl 0x841FE82A`（后置）与
    `dly_tsk(10)` 照常执行 —— 固件更新检查的行为与未改造时完全一致。
    用 `bx` 而非 `bl` 实现尾调用，避免多压一层栈。

    状态判定（幂等，安全）：
      hook 当前值 == 新值  → 跳过装配，只补回调槽
      hook 当前值 == 原值  → 装入新值 + 刷 cache
      其它                → 什么都不改，直接尾调用（说明有别的 mod 在改它）
    """
    from gx9_loader_blob import Asm  # noqa: PLC0415

    a = Asm(BLOB_BASE)

    def load_imm(rd: str, val: int) -> None:
        """movw/movt 组合：rd = val（32 位）。movw/movt 支持任意 Rd（4 位）。"""
        a.movw(rd, val & 0xFFFF)
        a.movt(rd, (val >> 16) & 0xFFFF)

    def bx_reg_full(rm: str) -> None:
        """BX Rm —— `0100 0111 0 Rm(4) 000`。

        ⚠️ 不能用 gx9_loader_blob.bx_reg：它走 _rm_lo（regnum & 7），
           对 r12 会编码成 bx r4。这里用完整的 4 位 Rm。
        """
        hw = 0x4700 | ((int(rm[1:]) & 0xF) << 3)
        a._emit(struct.pack("<H", hw), f"bx {rm}")

    a.push(["r4", "r5", "r6", "lr"])

    # ---- 1) 读 hook 当前值，判断状态 ----
    load_imm("r4", HOOK_SITE)
    a.ldr_imm("r0", "r4", 0)              # r0 = 当前指令
    load_imm("r5", HOOK_NEW_WORD)
    a.cmp_reg("r0", "r5")
    beq_at = a.code_len()
    a.buf += b"\x00\x00"                  # beq → setcb（已装配过）
    load_imm("r5", HOOK_OLD_WORD)
    a.cmp_reg("r0", "r5")
    bne_at = a.code_len()
    a.buf += b"\x00\x00"                  # bne → done（未知状态，放弃装配）

    # ---- 2) 装 hook（4 字节对齐，单次 32 位写）----
    a.str_imm("r5", "r4", 0)              # r5 已是 HOOK_NEW_WORD

    # ---- 3) 刷 cache：dmb → dcache clean → icache 全核失效 ----
    a._emit(bytes.fromhex("bff35f8f"), "dmb sy")
    a.mov("r0", "r4")                     # dcache_clean(hook 所在行)
    a.movs("r1", 64)                      # 一个 cache line
    dcache_lit_at = a.code_len()
    a.buf += b"\x00\x00"                  # ldr r6,=DCACHE_CLEAN 占位
    a.blx_reg("r6")
    icache_lit_at = a.code_len()
    a.buf += b"\x00\x00"                  # ldr r6,=ICACHE_INVAL 占位
    a.blx_reg("r6")

    # ---- 4) 填回调槽 ----
    # 分支只允许前向，所以这一段放在装配之后。
    setcb_at = a.code_len()
    load_imm("r4", CB_ADDR)
    load_imm("r0", cb_target)
    a.str_imm("r0", "r4", 0)

    # ---- 5) 调原函数，然后从栈里恢复 A 站点的返回地址 ----
    #
    # ⚠️ Thumb 的 PUSH/POP 只有 r0-r7 + (push: LR / pop: PC) 两种形式，
    #    **没有 "pop {..., lr}"**（bit8 在 pop 里是 PC）。
    #    所以不能写「pop {r4,r5,r6,lr}; bx r3」—— 那会被编码成 pop 到 pc 而直接跳走。
    #
    # 正确做法（与原行为完全等价）：
    #     push {r4,r5,r6,lr}   保存 A 站点的返回地址
    #     ...装配...
    #     blx  r3              调用原函数（LR 被改写，但我们不用它）
    #     pop  {r4,r5,r6,pc}   pc ← 栈里的 LR = 0x83F79062，回到 A 站点后续指令
    done_at = a.code_len()
    load_imm("r3", ORIG_RETURN)           # r3 = 0x83F7BF94（updater 检查入口）
    a.blx_reg("r3")
    a.pop(["r4", "r5", "r6", "pc"])       # 注：编码器的 bit8 就是 PC，语义正确

    code_len = a.code_len()

    # ---- 字面量池：紧随代码（偏移 < 4095）----
    while a.code_len() % 4:
        a.buf += b"\x00"
    lit_dc = BLOB_BASE + a.code_len()
    a.buf += struct.pack("<I", DCACHE_CLEAN)
    lit_ic = BLOB_BASE + a.code_len()
    a.buf += struct.pack("<I", ICACHE_INVAL)

    # ---- 回填 ldr 字面量 ----
    def fill_ldr(at: int, rd: str, target: int) -> None:
        pc = (BLOB_BASE + at + 4) & ~3
        disp = target - pc
        if not (0 <= disp <= 4095 and disp % 4 == 0):
            raise SystemExit(f"⛔ ldr 回填失败 @{BLOB_BASE+at:#x}: {disp:#x}")
        struct.pack_into("<H", a.buf, at, 0x4800 | (int(rd[1:]) << 8) | (disp // 4))

    fill_ldr(dcache_lit_at, "r6", lit_dc)
    fill_ldr(icache_lit_at, "r6", lit_ic)

    # ---- 回填条件分支（16 位，前向）----
    def fill_bcond(at: int, target_off: int, cond: str) -> None:
        at_rt = BLOB_BASE + at
        off = (BLOB_BASE + target_off) - (at_rt + 4)
        if off % 2 or not (-128 <= off // 2 <= 127):
            raise SystemExit(f"⛔ {cond} 偏移超范围：{off:#x}")
        op = {"beq": 0xD000, "bne": 0xD100}[cond]
        struct.pack_into("<H", a.buf, at, op | ((off // 2) & 0xFF))

    fill_bcond(beq_at, setcb_at, "beq")
    fill_bcond(bne_at, done_at, "bne")

    blob = bytes(a.buf)
    listing = [f"{i.mnemonic} {i.op_str}" for i in a._md.disasm(blob[:code_len], BLOB_BASE)]
    return blob, listing, code_len


# ---------------------------------------------------------------- 组装
def build(invert: bool = True) -> tuple[bytes, dict]:
    """生成完整 blob：loader + trampoline + 演示载荷，放在同一个 4 KiB 对齐的区内。"""
    tramp, tramp_list, tramp_code_len = build_tramp()
    demo, demo_list, demo_code_len = build_demo_payload(invert=invert)

    # trampoline 里的回调字面量必须指向载荷入口（Thumb 位）
    cb_target = (DEMO_BASE | 1)
    tramp = bytearray(tramp)
    struct.pack_into("<I", tramp, CB_ADDR - TRAMP_BASE, cb_target)

    loader, loader_list, loader_code_len = build_loader(cb_target)

    # 布局：三者按运行时地址排布，中间用 0x00 填充（0x00 在 Thumb 里是 movs r0,r0，不会被执行）
    end = max(DEMO_BASE + len(demo), TRAMP_BASE + len(tramp), BLOB_BASE + len(loader))
    size = end - BLOB_BASE
    if size > 0x80000:
        raise SystemExit(f"⛔ blob 过大：{size:,} B")

    blob = bytearray(b"\x00" * size)
    blob[0:len(loader)] = loader
    blob[TRAMP_BASE - BLOB_BASE:TRAMP_BASE - BLOB_BASE + len(tramp)] = tramp
    blob[DEMO_BASE - BLOB_BASE:DEMO_BASE - BLOB_BASE + len(demo)] = demo

    info = dict(size=size,
                loader_len=len(loader), loader_code_len=loader_code_len,
                tramp_len=len(tramp), tramp_code_len=tramp_code_len,
                demo_len=len(demo), demo_code_len=demo_code_len,
                loader_list=loader_list, tramp_list=tramp_list, demo_list=demo_list,
                cb_target=cb_target)
    return bytes(blob), info


def verify(blob: bytes, info: dict) -> None:
    print(f"=== 链路 blob · {len(blob):,} B · {BLOB_BASE:#x}..{BLOB_BASE+len(blob):#x} ===")
    print()
    print(f"--- loader @ {BLOB_BASE:#x}  ({info['loader_len']} B) ---")
    for i, t in enumerate(info["loader_list"]):
        print(f"  [{i:2d}] {t}")
    print()
    print(f"--- trampoline @ {TRAMP_BASE:#x}  ({info['tramp_len']} B) ---")
    print(f"      {len(info['tramp_list'])} 条指令（详见 tools/gx9_tramp.py）")
    print(f"--- 演示载荷 @ {DEMO_BASE:#x}  ({info['demo_len']:,} B) ---")
    print(f"      {len(info['demo_list'])} 条指令 + 729 节点")
    print()

    # ---- 关键事实校验 ----
    failures: list[str] = []

    def check(cond: bool, msg: str) -> None:
        print(f"  {'✅' if cond else '❌'} {msg}")
        if not cond:
            failures.append(msg)

    # 1) 回调字面量指向载荷
    cb = struct.unpack_from("<I", blob, CB_ADDR - BLOB_BASE)[0]
    check(cb == info["cb_target"],
          f"回调槽 @{CB_ADDR:#x} = {cb:#x}（期望 {info['cb_target']:#x}）")

    # 2) loader 的三条 blx：dcache / icache / 原函数
    #    注意用 loader_code_len（只含代码段）——loader_len 还包含字面量池，
    #    把数据当指令反汇编会得到垃圾（本项目已踩过类似坑）。
    md = _md()
    loader_code = blob[:info["loader_code_len"]]
    blx = [i for i in md.disasm(loader_code, BLOB_BASE) if i.mnemonic == "blx"]
    check(len(blx) == 3, f"loader blx 数量 = {len(blx)}（期望 3：dcache / icache / 原函数）")

    # 3) loader 必须以 pop 到 pc 收尾（恢复 A 站点的返回地址）
    ins = list(md.disasm(loader_code, BLOB_BASE))
    check(ins[-1].mnemonic == "pop" and "pc" in ins[-1].op_str,
          f"loader 末指令 = {ins[-1].mnemonic} {ins[-1].op_str}（期望 pop {{.., pc}}）")

    # 4) 三段区间互不重叠（用独立变量，不污染前面的结果）
    ranges = [("loader", (BLOB_BASE, BLOB_BASE + info["loader_len"])),
              ("tramp", (TRAMP_BASE, TRAMP_BASE + info["tramp_len"])),
              ("demo", (DEMO_BASE, DEMO_BASE + info["demo_len"]))]
    overlap = []
    for i in range(len(ranges)):
        for j in range(i + 1, len(ranges)):
            n1, r1 = ranges[i]
            n2, r2 = ranges[j]
            if not (r1[1] <= r2[0] or r2[1] <= r1[0]):
                overlap.append(f"{n1}/{n2}")
    check(not overlap, f"三段区间互不重叠{'（重叠：' + ','.join(overlap) + '）' if overlap else ''}")

    # 5) 上界
    check(BLOB_BASE + len(blob) < 0x847F0000,
          f"末端 {BLOB_BASE+len(blob):#x} < 0x847F0000（blob 区上界）")

    if failures:
        raise SystemExit(f"⛔ 链路自校验失败（{len(failures)} 项）")


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    blob, info = build()
    verify(blob, info)
    if cmd == "emit":
        out = Path(sys.argv[2] if len(sys.argv) > 2 else "out/GX9CHAIN.bin")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        print(f"\n已写出 {out}  ({len(blob):,} 字节)")
        print(f"sha256 {hashlib.sha256(blob).hexdigest()}")
    elif cmd == "stage2":
        # 造出带链路的包（公钥 + A 站点 + 完整 blob）
        import subprocess  # noqa: PLC0415
        out_chain = ROOT / "out" / "GX9CHAIN.bin"
        out_chain.parent.mkdir(parents=True, exist_ok=True)
        out_chain.write_bytes(blob)
        print(f"\n链路 blob → {out_chain}  ({len(blob):,} B)")
        r = subprocess.run([sys.executable, str(ROOT / "tools" / "gx9_patch.py"), "build",
                             "--blob", str(out_chain),
                             "--out", str(ROOT / "out" / "packages" / "GX9_lut.bin")])
        return r.returncode
    elif cmd != "check":
        print(f"未知命令 {cmd!r}（check | emit | stage2）", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
