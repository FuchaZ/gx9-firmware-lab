#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 图像管线 trampoline 生成器（手工编码 Thumb-2，逐指令 capstone 自校验）

挂点：0x841BAFC0（原 `bl 0x841BA9EC`）

为什么需要 trampoline（与 GX80 的契约不同，2026-12-06 实测）：

    GX80  0x0E6842  bl 0x0F7024     r0=type, r1=index → 返回 r0 = image
    GX9   0x841BAFC0 bl 0x841BA9EC  r0 = 结构指针；builder **返回时不设 r0**

    image 由 builder 内部这样取（0x841BA9EC）：
        add.w r4, r0, #0xd8          ; 字段基址
        ldr.w r1, [r4, #0x2e8]       ; image 索引
        movs  r0, #1                 ; kind = 1
        bl    0x8405056C             ; → image 指针（纯查表，无副作用）
        ...
        blx   0x841B4D0C             ; memcpy(image, src, 0x210C)

    所以本 trampoline 用**同一个查表函数**再取一次指针。

⚠️ 已排除的错误假设（记录，避免重复）：调用点 0x841BAFC8 的 `r6` 不是 image。
   r6 来自 `0x842050A2([r4+0x3c0])`，随后被 `0x8417E3AC`（ARM 版 memset）
   以长度 `0xa28` 清零 —— 它是另一个 2600 字节的缓冲，
   装不下 8460 字节的 image，更不含 +0x14E4 的 LUT section。

用法：
    python tools/gx9_tramp.py check      # 生成 + 自校验（不写文件）
    python tools/gx9_tramp.py emit out.bin
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJ / "tools"))

from gx9_loader_blob import Asm, _hex, _r, _regnum, _rm_lo  # noqa: E402

# ---------------------------------------------------------------- 常量

TRAMP_BASE = 0x84759000      # 与 loader blob（0x84758000）同区，错开 4 KiB
BUILDER = 0x841BA9EC         # 原被替换的 builder
GET_IMAGE = 0x8405056C       # (kind, idx) -> 指针；kind=1 → base + idx*0x210C
HOOK_SITE = 0x841BAFC0       # 改造点（原字节 fff714fd = bl 0x841ba9ec）

STRUCT_FIELDS = 0x0D8        # 结构指针 + 0xd8 = 字段基址
IMAGE_IDX_OFF = 0x2E8        # [字段基址 + 0x2e8] = image 索引
IMAGE_SIZE = 0x210C          # register image 大小（仅文档用）

CB_OFF = 0x100               # ip_edit 回调指针的字面量偏移（代码 < 0x100 即可）
CB_ADDR = TRAMP_BASE + CB_OFF

HOOK_ORIG = bytes.fromhex("fff714fd")   # 原指令字节，改造前必须校验


def _bl(self, target: int) -> None:
    """BL <target> —— T1 编码（32 位），穷举自校验。

    hw1: 11110 S imm10
    hw2: 11 J1 1 J2 imm11      （注意与 B.W 的 10 J1 1 J2 只差 bit14）
    """
    at = self.base + len(self.buf)
    off = target - (at + 4)
    if off % 2:
        raise SystemExit(f"⛔ bl 偏移奇：{off:#x}")
    if not (-0x1000000 <= off <= 0xFFFFFE):
        raise SystemExit(f"⛔ bl 超范围：{off:#x}")
    a25 = off & 0x1FFFFFF
    s = (a25 >> 24) & 1
    i1 = (a25 >> 23) & 1
    i2 = (a25 >> 22) & 1
    imm10 = (a25 >> 12) & 0x3FF
    imm11 = (a25 >> 1) & 0x7FF
    j1 = (1 - (i1 ^ s)) & 1
    j2 = (1 - (i2 ^ s)) & 1
    hw1 = 0xF000 | (s << 10) | imm10
    hw2 = 0xD000 | (j1 << 13) | (j2 << 11) | imm11
    raw = struct.pack("<HH", hw1, hw2)
    got = next(self._md.disasm(raw, at), None)
    if got is None or not got.mnemonic.startswith("bl"):
        raise SystemExit(f"⛔ bl 编码不可解码 @ {at:#x}: {raw.hex()}")
    # capstone 对 bl 的操作数带 '#' 前缀（如 '#0x8405056c'），归一化后比较
    got_tgt = got.op_str.strip().lstrip("#")
    if got_tgt != _hex(target):
        raise SystemExit(
            f"⛔ bl 目标不符 @ {at:#x}\n   期望 {_hex(target)}\n   实得 {got.op_str}")
    self.buf += raw


Asm.bl = _bl      # type: ignore[attr-defined]


def _cbz(self, rn: str, target: int) -> None:
    """CBZ rn, <target> —— T1 编码 `1011 00i 1 imm5 Rn`。范围 +0..+62。"""
    at = self.base + len(self.buf)
    off = target - (at + 4)
    if off % 2 or not (0 <= off <= 62):
        raise SystemExit(f"⛔ cbz 偏移超出 T1 范围：{off:#x}（只支持前向 +0..+62）")
    imm5 = (off >> 1) & 0x1F
    i = (off >> 6) & 1
    hw = 0xB100 | (i << 9) | (imm5 << 3) | (int(rn[1:]) & 7)
    self._emit(struct.pack("<H", hw), f"cbz {rn}, {_hex(target)}")


Asm.cbz = _cbz    # type: ignore[attr-defined]


def _subs_imm8(self, rd: str, imm: int) -> None:
    """SUBS Rd, #imm8 —— T1 编码 001 11 Rd(3) imm8（0x3800）。用于循环计数。"""
    if not (0 <= imm <= 0xFF):
        raise SystemExit(f"⛔ subs 立即数超范围：{imm:#x}")
    self._emit(struct.pack("<H", 0x3800 | (_r(rd) << 8) | imm),
               f"subs {rd}, {_hex(imm)}")


Asm.subs_imm8 = _subs_imm8    # type: ignore[attr-defined]


def _strb_imm5(self, rt: str, rn: str, imm: int) -> None:
    """STRB Rt,[Rn,#imm5] —— T1 编码 011 1 imm5 Rn(3) Rt(3)（0x7000）。"""
    if not (0 <= imm <= 31):
        raise SystemExit(f"⛔ strb 偏移超范围：{imm:#x}")
    self._emit(struct.pack("<H", 0x7000 | ((imm // 1) << 6) | (_rm_lo(rn) << 3) | _r(rt)),
               f"strb {rt}, [{rn}, {_hex(imm)}]" if imm else f"strb {rt}, [{rn}]")


Asm.strb_imm5 = _strb_imm5    # type: ignore[attr-defined]


def _strh_imm5(self, rt: str, rn: str, imm: int) -> None:
    """STRH Rt,[Rn,#imm5*2] —— T1 编码 100 0 imm5 Rn(3) Rt(3)（0x8000）。"""
    if imm % 2 or not (0 <= imm <= 62):
        raise SystemExit(f"⛔ strh 偏移不合法：{imm:#x}")
    self._emit(struct.pack("<H", 0x8000 | ((imm // 2) << 6) | (_rm_lo(rn) << 3) | _r(rt)),
               f"strh {rt}, [{rn}, {_hex(imm)}]" if imm else f"strh {rt}, [{rn}]")


Asm.strh_imm5 = _strh_imm5    # type: ignore[attr-defined]


def _movw(self, rd: str, imm: int) -> None:
    """MOVW Rd,#imm16 —— T3 编码 11110 i 10 0100 imm4 | 0 imm3 Rd imm8。"""
    if not (0 <= imm <= 0xFFFF):
        raise SystemExit(f"⛔ movw 立即数超范围：{imm:#x}")
    i = (imm >> 11) & 1
    imm4 = (imm >> 12) & 0xF
    imm3 = (imm >> 8) & 0x7
    imm8 = imm & 0xFF
    hw1 = 0xF240 | (i << 10) | imm4
    hw2 = (imm3 << 12) | ((_regnum(rd) & 0xF) << 8) | imm8
    self._emit(struct.pack("<HH", hw1, hw2), f"movw {rd}, {_hex(imm)}")


Asm.movw = _movw    # type: ignore[attr-defined]


def _movt(self, rd: str, imm: int) -> None:
    """MOVT Rd,#imm16 —— T1 编码 11110 i 10 1100 imm4 | 0 imm3 Rd imm8。"""
    if not (0 <= imm <= 0xFFFF):
        raise SystemExit(f"⛔ movt 立即数超范围：{imm:#x}")
    i = (imm >> 11) & 1
    imm4 = (imm >> 12) & 0xF
    imm3 = (imm >> 8) & 0x7
    imm8 = imm & 0xFF
    hw1 = 0xF2C0 | (i << 10) | imm4
    hw2 = (imm3 << 12) | ((_regnum(rd) & 0xF) << 8) | imm8
    self._emit(struct.pack("<HH", hw1, hw2), f"movt {rd}, {_hex(imm)}")


Asm.movt = _movt    # type: ignore[attr-defined]


def build() -> tuple[bytes, list[str], int]:
    """生成 trampoline 字节，返回 (字节, 逐条反汇编文本, 代码长度)。"""
    a = Asm(TRAMP_BASE)

    a.push(["r4", "r5", "r6", "lr"])      # 调用者后续要用 r4/r5/r6
    a.mov("r5", "r4")                      # r5 = 结构指针（进入时 r4 即结构）
    a.add_w_imm("r4", "r4", STRUCT_FIELDS) # r4 = 结构 + 0xd8
    a.ldr_imm("r1", "r4", IMAGE_IDX_OFF)   # r1 = image 索引
    a.movs("r0", 1)                        # kind = 1（与 builder 一致）
    a.bl(GET_IMAGE)                        # r0 = image 指针
    a.mov("r6", "r0")                      # 暂存 image

    a.mov("r0", "r5")
    a.bl(BUILDER)                          # 原 builder：把内容 memcpy 进 image

    a.ldr_literal("r3", CB_ADDR)           # r3 = &ip_edit_cb
    a.ldr_imm("r3", "r3", 0)               # r3 = ip_edit_cb 的值
    # cbz 跳过下面 3 条（mov/movs/blx = 6 字节）：目标 = 当前 + 2 + 6 = 当前 + 8
    a.cbz("r3", TRAMP_BASE + len(a.buf) + 8)
    a.mov("r0", "r6")                      # r0 = image
    a.movs("r1", 0)                        # r1 = type（GX9 无 type，固定 0）
    a.blx_reg("r3")                        # ip_edit(image, 0)

    a.pop(["r4", "r5", "r6", "pc"])

    code = bytes(a.buf)
    if len(code) > CB_OFF:
        raise SystemExit(f"⛔ 代码 {len(code)} 字节超过回调字面量偏移 {CB_OFF:#x}")

    # 字面量：ip_edit 回调地址，初值 0（未安装）
    blob = code + b"\x00" * (CB_OFF - len(code)) + struct.pack("<I", 0)
    listing = [f"{i.mnemonic} {i.op_str}" for i in a._md.disasm(code, TRAMP_BASE)]
    return blob, listing, len(code)


def verify(blob: bytes, listing: list[str], code_len: int) -> None:
    md = Asm(TRAMP_BASE)._md
    print(f"=== trampoline @ {TRAMP_BASE:#x} · {len(listing)} 条 · 代码 {code_len} B "
          f"+ 填充 {CB_OFF - code_len} B + 字面量 4 B ===")
    for i, text in enumerate(listing):
        print(f"  [{i:2d}] {text}")
    print()
    # 1. 每条指令边界必须干净：只反汇编代码段，不含填充与字面量
    again = list(md.disasm(blob[:code_len], TRAMP_BASE))
    if len(again) != len(listing):
        raise SystemExit(f"⛔ 指令边界不一致：{len(listing)} vs {len(again)}")
    # 2. bl 目标核对
    for ins in again:
        if ins.mnemonic == "bl":
            tgt = int(ins.op_str.lstrip("#"), 0)
            if tgt not in (GET_IMAGE, BUILDER):
                raise SystemExit(f"⛔ 意外的 bl 目标 {tgt:#x}")
    # 3. cbz 目标必须落在 pop 之前（即跳过 3 条后到达 pop）
    cbz = [i for i in again if i.mnemonic == "cbz"]
    if len(cbz) != 1:
        raise SystemExit(f"⛔ cbz 数量异常：{len(cbz)}")
    tgt = int(cbz[0].op_str.split(",")[-1].strip().lstrip("#"), 0)
    last = again[-1]
    if tgt != last.address:
        raise SystemExit(f"⛔ cbz 目标 {tgt:#x} 不等于最后一条 {last.address:#x}")
    # 4. 回调字面量
    cb = struct.unpack_from("<I", blob, CB_OFF)[0]
    if cb != 0:
        raise SystemExit(f"⛔ 回调字面量初值应为 0，实得 {cb:#x}")
    print(f"  ✅ 指令边界干净（{len(again)} 条，仅代码段）")
    print(f"  ✅ 两条 bl 目标正确：{GET_IMAGE:#x}（查表）/ {BUILDER:#x}（原 builder）")
    print(f"  ✅ cbz 跳过 3 条后正好落在 pop @ {last.address:#x}")
    print(f"  ✅ 回调字面量 @ {CB_ADDR:#x} 初值 = 0（未安装时安全跳过）")
    print()
    # 5. hook 点偏移可达性
    off = TRAMP_BASE - (HOOK_SITE + 4)
    print(f"  hook 点 {HOOK_SITE:#x} → trampoline 偏移 = {off:+#x}（Thumb BL 范围 ±16 MiB）")
    if not (-0x1000000 <= off <= 0xFFFFFE):
        raise SystemExit("⛔ hook 点跳不到 trampoline")
    print(f"  ✅ {HOOK_SITE:#x} 原字节必须为 {HOOK_ORIG.hex()}（bl 0x841ba9ec）")


# ---------------------------------------------------------------- 演示载荷：ip_edit
#
# 目的：证明「loader → trampoline → ip_edit → image 被改写」整条链路是通的。
# 做法：每帧把一张**反相** LUT 写进 image 的 LUT section。
#       若画面整体反相，说明每一环都正常（包括 trampoline 拿到了正确的 image）。
#
# 反相表 = Y 轴取 63-y，色度恒为 32（中性）。肉眼极易辨认。

DEMO_BASE = 0x84759200        # 与 trampoline（0x84759000）错开，4 字节对齐

GRP_ORDER = [0, 4, 1, 2, 5, 6, 3, 7]


def demo_lut_nodes(invert: bool = True) -> list[int]:
    """生成 729 个打包节点（每项 u32：低 16 位 = Y，高 16 位 = Cb|Cr<<6）。"""
    lut = bytearray()
    for i in range(9):            # Y
        for k in range(9):        # Cb
            for j in range(9):    # Cr
                y = (8 - i) * 8 if invert else i * 8
                lut += bytes([min(y, 63), 32, 32])
    out = []
    for d in range(8):
        pb, pc, pa = d & 1, (d >> 1) & 1, (d >> 2) & 1
        for g in range(8):
            want = GRP_ORDER[g]
            for i in range(pa, 9, 2):
                for k in range(pc, 9, 2):
                    for j in range(pb, 9, 2):
                        if (((i == 8) << 2) | ((j == 8) << 1) | (k == 8)) != want:
                            continue
                        e = (i * 9 + k) * 9 + j
                        a = lut[e * 3 + 0] & 63
                        bc = (lut[e * 3 + 2] & 63) | ((lut[e * 3 + 1] & 63) << 6)
                        out.append(a | (bc << 16))
    if len(out) != 729:
        raise SystemExit(f"⛔ 节点数 {len(out)} != 729")
    return out


def build_demo_payload(invert: bool = True) -> tuple[bytes, list[str], int]:
    """生成演示 ip_edit。返回 (字节, 反汇编, 代码长度)。

    签名与 trampoline 的调用约定一致：void ip_edit(u8 *image, u32 type)。
    """
    a = Asm(DEMO_BASE)
    nodes = demo_lut_nodes(invert)

    a.push(["r4", "r5", "r6", "lr"])
    a.mov("r4", "r0")                    # r4 = image
    a.add_w_imm("r4", "r4", 0xFFF)       # +0xFFF
    a.add_w_imm("r4", "r4", 0x4E5)       # = +0x14E4 → r4 = &LUT section
    a.movs("r2", 5)
    a.strb_imm5("r2", "r4", 4)           # flags = 0x05
    a.movs("r2", 0)
    a.strh_imm5("r2", "r4", 6)           # value = 0
    a.movs("r2", 7)
    a.str_imm("r2", "r4", 8)             # mode = 7（custom）

    # 拷贝 729 个 u32
    ldr_nodes_at = a.code_len()
    a.buf += b"\x00\x00"                 # ldr r6,=nodes 占位
    a.add_w_imm("r5", "r4", 0x00C)       # r5 = &nodes
    a.movw("r3", 729)
    loop_at = DEMO_BASE + a.code_len()
    a.ldr_imm("r2", "r6", 0)
    a.str_imm("r2", "r5", 0)
    a.adds_imm8("r6", 4)
    a.adds_imm8("r5", 4)
    a.subs_imm8("r3", 1)
    a.bne_short(loop_at)

    # 签名 8 字节（serial = 1，与 gx9_lut.h 的 gx9_sig_write 同格式）
    a.movw("r2", 0x0001)
    a.movt("r2", 0x4C00)                 # 0x4C000001
    a.str_imm("r2", "r4", 0xB70)
    a.movw("r2", 0x5800)
    a.movt("r2", 0x4C33)                 # 0x4C335800
    a.str_imm("r2", "r4", 0xB74)

    a.pop(["r4", "r5", "r6", "pc"])

    code = bytes(a.buf)
    code_len = len(code)

    # 字面量池：紧跟在代码后（距离 < 4095）
    while len(code) % 4:
        code += b"\x00"
    nodes_addr = DEMO_BASE + len(code) + 4     # 字面量之后
    lit_at = DEMO_BASE + len(code)
    code += struct.pack("<I", nodes_addr)

    # 节点表
    blob = bytearray(code)
    for v in nodes:
        blob += struct.pack("<I", v)

    # 回填 ldr r6,=nodes
    pc = (DEMO_BASE + ldr_nodes_at + 4) & ~3
    disp = lit_at - pc
    if not (0 <= disp <= 4095 and disp % 4 == 0):
        raise SystemExit(f"⛔ 演示载荷 ldr 偏移不适用：{disp:#x}")
    struct.pack_into("<H", blob, ldr_nodes_at, 0x4800 | (6 << 8) | (disp // 4))

    listing = [f"{i.mnemonic} {i.op_str}"
               for i in a._md.disasm(bytes(blob[:code_len]), DEMO_BASE)]
    return bytes(blob), listing, code_len


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    blob, listing, code_len = build()
    verify(blob, listing, code_len)
    if cmd == "emit":
        out = Path(sys.argv[2] if len(sys.argv) > 2 else "out/GX9TRAMP.bin")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        print(f"\n已写出 {out}  ({len(blob)} 字节)")
    elif cmd != "check":
        print(f"未知命令 {cmd!r}（check | emit）", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
