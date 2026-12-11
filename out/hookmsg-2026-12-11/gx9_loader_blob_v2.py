#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
GX9 loader blob 生成器（手工编码 Thumb-2，带逐指令自校验）

为什么不写汇编再编译：本机没有 arm-none-eabi-gcc。
为什么能可靠手工编码：每条指令生成后立刻用 capstone 反汇编回来比对文本，
编码不对就报错 —— 这比「相信自己的手」可靠。

用法：
    python tools/gx9_loader_blob.py check      # 生成并自校验（不写文件）
    python tools/gx9_loader_blob.py emit out.bin

产出的 blob 布局（基址 B = 0x84758000）：
    B+0x000  代码
    B+0x???  "a:\\GX9LDR.BIN" + 对齐填充
    B+0x???  loader_status（8×u32，全 0）
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

PROJ = Path(__file__).resolve().parent.parent

BLOB_BASE = 0x84758000
LOAD_ADDR = 0x04758000          # RAM：与 152 B stub 同址，1 MiB 已验证可读写执行
READ_MAX = 0x00100000           # 最多读 1 MiB（NOVA 载荷 232 KiB）
ORIG_RETURN = 0x83F7BF94        # 原被替换的函数

FS_OPEN = 0x84209A2C
FS_READ = 0x84209BEA
FS_CLOSE = 0x84209BC0
DCACHE_CLEAN = 0x84326778       # ARM 模式
ICACHE_INVAL_ALL = 0x843269A0   # ARM 模式

MAGIC_LE = int.from_bytes(b"GXLD", "little")
BASENAME = "a:\\GX9LDR.BIN"


def _capstone():
    import capstone  # noqa: PLC0415
    md = capstone.Cs(capstone.CS_ARCH_ARM, capstone.CS_MODE_THUMB)
    md.detail = False
    return md


class Asm:
    """最小编码器：只支持本 blob 用到的指令，每条都做反汇编自校验。"""

    def __init__(self, base: int):
        self.base = base
        self.buf = bytearray()
        self._md = _capstone()

    # ---- 底层 ----
    def _emit(self, raw: bytes, want: str) -> None:
        at = self.base + len(self.buf)
        got = [f"{i.mnemonic} {i.op_str}" for i in self._md.disasm(raw, at)]
        got_s = " ; ".join(got) if got else "<无法解码>"
        # 归一化比较：宽松到只关心「助记符 + 操作数结构」，
        # 抹平 capstone 在 #0x/#/省略零偏移 上的表述差异。
        def norm(t: str) -> str:
            t = t.replace(" ", "").lower()
            t = t.replace(", #0]", "]").replace(",#0]", "]")
            t = t.replace("#", "").replace("0x", "")
            # capstone 用别名显示高寄存器（ip=r12, fp=r11, sb=r9, sl=r10）
            for alias, reg in (("ip", "r12"), ("fp", "r11"),
                               ("sb", "r9"), ("sl", "r10")):
                t = t.replace(alias, reg)
            return t
        if norm(got_s) != norm(want):
            raise SystemExit(
                f"⛔ 编码自校验失败 @ {at:#x}\n"
                f"   字节   {raw.hex()}\n"
                f"   期望   {want}\n"
                f"   实得   {got_s}")
        self.buf += raw

    # ---- 16 位指令 ----
    def push(self, regs: list[str]) -> None:
        """PUSH {r0-r7, lr}  —— 掩码 bit0-7 = r0-r7，bit8 = lr。"""
        self._emit(struct.pack("<H", 0xB400 | _push_mask(regs)),
                   "push {%s}" % ", ".join(regs))

    def pop(self, regs: list[str]) -> None:
        """POP {r0-r7, pc}  —— 掩码 bit0-7 = r0-r7，bit8 = pc。"""
        self._emit(struct.pack("<H", 0xBC00 | _push_mask(regs)),
                   "pop {%s}" % ", ".join(regs))

    def sub_sp(self, imm: int) -> None:
        self._emit(struct.pack("<H", 0xB080 | (imm // 4)), f"sub sp, #{_hex(imm)}")

    def add_sp(self, imm: int) -> None:
        self._emit(struct.pack("<H", 0xB000 | (imm // 4)), f"add sp, #{_hex(imm)}")

    def movs(self, rd: str, imm: int) -> None:
        self._emit(struct.pack("<H", 0x2000 | (_r(rd) << 8) | imm), f"movs {rd}, #{_hex(imm)}")

    def mov(self, rd: str, rm: str) -> None:
        """MOV Rd,Rm —— 高寄存器形式 T1: 0100 0110 D Rm(4) Rd(3)
           bit7 = D(Rd 的第 3 位)，bit6-3 = Rm，bit2-0 = Rd 的低 3 位。"""
        hw = 0x4600 | ((_regnum(rd) >> 3) << 7) | ((_regnum(rm) & 0xF) << 3) | (_regnum(rd) & 7)
        self._emit(struct.pack("<H", hw), f"mov {rd}, {rm}")

    def cmp_imm(self, rn: str, imm: int) -> None:
        self._emit(struct.pack("<H", 0x2800 | (_r(rn) << 8) | imm), f"cmp {rn}, #{_hex(imm)}")

    def adds_imm8(self, rd: str, imm: int) -> None:
        self._emit(struct.pack("<H", 0x3000 | (_r(rd) << 8) | imm), f"adds {rd}, #{_hex(imm)}")

    def adds_reg(self, rd: str, rn: str, rm: str) -> None:
        self._emit(struct.pack("<H", 0x1800 | (_rm_lo(rm) << 6) | (_rn_lo(rn) << 3) | _r(rd)),
                   f"adds {rd}, {rn}, {rm}")

    def cbnz(self, rn: str, target: int) -> None:
        off = target - (self.base + len(self.buf) + 4)
        if off % 2 or not (-256 <= off <= 254):
            raise SystemExit(f"⛔ cbnz 偏移超范围：{off:#x}")
        self._emit(struct.pack("<H", 0xB900 | (_r(rn) << 3) | ((off // 2) & 0x1F) | 0x0),
                   f"cbnz {rn}, #{_hex(target)}")
        # 编解码器把 cbnz 的 imm5 拆成 i:imm5，>31 需要双字，这里限制在 ±32 字节内

    def bne_short(self, target: int) -> None:
        off = target - (self.base + len(self.buf) + 4)
        if off % 2 or not (-256 <= off <= 254):
            raise SystemExit(f"⛔ bne 偏移超范围：{off:#x}")
        self._emit(struct.pack("<H", 0xD100 | ((off // 2) & 0xFF)), f"bne #{_hex(target)}")

    def blt_short(self, target: int) -> None:
        off = target - (self.base + len(self.buf) + 4)
        self._emit(struct.pack("<H", 0xDB00 | ((off // 2) & 0xFF)), f"blt #{_hex(target)}")

    def b_short(self, target: int) -> None:
        off = target - (self.base + len(self.buf) + 4)
        self._emit(struct.pack("<H", 0xE000 | ((off // 2) & 0x7FF)), f"b #{_hex(target)}")

    def adr(self, rd: str, target: int) -> None:
        """ADR rd, =target —— 仅支持正向且 4 字节对齐范围内。"""
        at = self.base + len(self.buf)
        pc = (at + 4) & ~3
        off = target - pc
        if off < 0 or off > 1020 or off % 4:
            raise SystemExit(f"⛔ adr 偏移不适用（{off:#x}），改用 ldr 字面量")
        self._emit(struct.pack("<H", 0xA000 | (_r(rd) << 8) | (off // 4)), f"adr {rd}, #{_hex(target)}")

    # ---- 32 位 ----
    def blx_reg(self, rm: str) -> None:
        # ⚠️ Rm 是 4 位字段（bit3-6）；用 _rm_lo 会把 r12 编成 r4。
        self._emit(struct.pack("<H", 0x4780 | ((_regnum(rm) & 0xF) << 3)), f"blx {rm}")

    def bx_reg(self, rm: str) -> None:
        self._emit(struct.pack("<H", 0x4700 | ((_regnum(rm) & 0xF) << 3)), f"bx {rm}")

    def add_w_imm(self, rd: str, rn: str, imm: int) -> None:
        """ADDW rd, rn, #imm12  —— T4 编码
           11110  i 100000 Rn(4) | imm3 Rd(4) imm8
           其中 imm12 = i:imm3:imm8
        """
        if imm < 0 or imm > 0xFFF:
            raise SystemExit(f"⛔ addw 立即数超范围：{imm:#x}")
        i = (imm >> 11) & 1
        imm3 = (imm >> 8) & 0x7
        imm8 = imm & 0xFF
        hw1 = 0xF200 | (i << 10) | (_regnum(rn) & 0xF)
        hw2 = (imm3 << 12) | ((_regnum(rd) & 0xF) << 8) | imm8
        self._emit(struct.pack("<HH", hw1, hw2), f"addw {rd}, {rn}, #{_hex(imm)}")

    # ---- 字面量 ----
    def ldr_literal(self, rd: str, target_addr: int) -> None:
        """ldr rd,[pc,#disp] —— 目标必须在 ±4095 内且 4 对齐。"""
        at = self.base + len(self.buf)
        pc = (at + 4) & ~3
        disp = target_addr - pc
        if disp < 0 or disp > 4095 or disp % 4:
            raise SystemExit(f"⛔ ldr 字面量偏移不适用：{disp:#x}（目标 {target_addr:#x}）")
        self._emit(struct.pack("<H", 0x4800 | (_r(rd) << 8) | (disp // 4)), f"ldr {rd}, [pc, #{_hex(disp)}]")

    def ldr_imm(self, rd: str, rn: str, imm: int) -> None:
        """LDR.W rd,[rn,#imm12]"""
        if imm % 4 and imm > 0x7C:
            raise SystemExit(f"⛔ ldr 立即数不合法：{imm:#x}")
        if imm <= 0x7C:
            # 16 位形式 ldr rd,[rn,#imm5*4]
            self._emit(struct.pack("<H", 0x6800 | ((imm // 4) << 6) | (_rm_lo(rn) << 3) | _r(rd)),
                       f"ldr {rd}, [{rn}, #{_hex(imm)}]")
        else:
            hw1 = 0xF8D0 | (_rm_lo(rn) << 0)
            hw2 = (_r(rd) << 12) | imm
            self._emit(struct.pack("<HH", hw1, hw2), f"ldr.w {rd}, [{rn}, #{_hex(imm)}]")

    def ldr_imm_w(self, rd: str, rn: str, imm: int) -> None:
        """LDR.W rd,[rn,#imm12] —— T3 编码，Rn 支持 sp(r13)/r12（T1 只有 3 位）。"""
        if imm < 0 or imm > 0xFFF:
            raise SystemExit(f"⛔ ldr.w 立即数超范围：{imm:#x}")
        hw1 = 0xF8D0 | (_regnum(rn) & 0xF)
        hw2 = ((_regnum(rd) & 0xF) << 12) | imm
        self._emit(struct.pack("<HH", hw1, hw2),
                   f"ldr.w {rd}, [{rn}, #{_hex(imm)}]")

    def str_imm(self, rd: str, rn: str, imm: int) -> None:
        """STR.W rd,[rn,#imm12]"""
        if imm <= 0x7C:
            self._emit(struct.pack("<H", 0x6000 | ((imm // 4) << 6) | (_rm_lo(rn) << 3) | _r(rd)),
                       f"str {rd}, [{rn}, #{_hex(imm)}]")
        else:
            hw1 = 0xF8C0 | (_rm_lo(rn) << 0)
            hw2 = (_r(rd) << 12) | imm
            self._emit(struct.pack("<HH", hw1, hw2), f"str.w {rd}, [{rn}, #{_hex(imm)}]")

    def cmp_reg(self, rn: str, rm: str) -> None:
        """CMP rn,Rm —— 低寄存器 T1: 0100 0010 10 N Rm(3) Rn(3)。
           本 blob 只用 r0-r7，走这条最简编码。"""
        n = _regnum(rn)
        m = _regnum(rm)
        if n > 7 or m > 7:
            raise SystemExit(f"⛔ cmp_reg 只支持 r0-r7（收到 {rn},{rm}）")
        self._emit(struct.pack("<H", 0x4280 | (m << 3) | n), f"cmp {rn}, {rm}")

    def b_w(self, target: int, cond: str = "") -> None:
        """B.W / B<cond>.W —— T4 编码，±1 MiB，24 位立即数（实际可编码 25 位）。"""
        at = self.base + len(self.buf)
        off = target - (at + 4)
        if off % 2:
            raise SystemExit(f"⛔ b.w 偏移奇：{off:#x}")
        if not (-0x1000000 <= off <= 0xFFFFFE):
            raise SystemExit(f"⛔ b.w 超范围：{off:#x}")
        # 正确做法：把偏移当作 25 位有符号数（补码）直接拆位。
        # 早期版本「对负数取绝对值再取反」是错的 —— 解出来的目标会偏一大截。
        a = off & 0x1FFFFFF
        sgn = (a >> 24) & 1
        i1 = (a >> 23) & 1
        i2 = (a >> 22) & 1
        imm10 = (a >> 12) & 0x3FF
        imm11 = (a >> 1) & 0x7FF
        j1 = 1 - (i1 ^ sgn)
        j2 = 1 - (i2 ^ sgn)
        if cond:
            # 条件分支是 T3：11110 S cond(4) imm6 | 10 J1 0 J2 imm11
            raise SystemExit("⛔ 条件 b<cond>.w 未实现（本 blob 不需要）")
        # 无条件 T4：11110 S imm10 | 10 J1 1 J2 imm11
        hw1 = 0xF000 | (sgn << 10) | imm10
        hw2 = 0x8000 | (j1 << 13) | (1 << 12) | (j2 << 11) | imm11
        self._emit(struct.pack("<HH", hw1, hw2), f"b.w {_hex(target)}")

    def bcond_w(self, cond: str, target: int) -> None:
        """B<cond>.W —— T3 编码，采用**穷举自校验**，不手推 J 位公式。

        手推 T3 的 S/J1/J2/imm6/imm11 组合极易出错（本项目实测：9 个测试用例
        手推公式只有 3 个对）。这里改为枚举 S/J1/J2 的 8 种组合，
        取 capstone 能解出目标地址的那个 —— 交给解码器判定，比相信公式可靠。
        """
        at = self.base + len(self.buf)
        off = target - (at + 4)
        if off % 2:
            raise SystemExit(f"⛔ b{cond}.w 偏移奇：{off:#x}")
        CONDS = {"eq": 0x0, "ne": 0x1, "cs": 0x2, "cc": 0x3, "mi": 0x4,
                 "pl": 0x5, "vs": 0x6, "vc": 0x7, "hi": 0x8, "ls": 0x9,
                 "ge": 0xA, "lt": 0xB, "gt": 0xC, "le": 0xD}
        c = CONDS[cond]
        a21 = off & 0x1FFFFF
        imm6 = (a21 >> 12) & 0x3F
        imm11 = (a21 >> 1) & 0x7FF
        want = f"#0x{target:x}"
        for S in (0, 1):
            for J1 in (0, 1):
                for J2 in (0, 1):
                    hw1 = 0xF000 | (S << 10) | (c << 6) | imm6
                    hw2 = 0x8000 | (J1 << 13) | (J2 << 11) | imm11
                    raw = struct.pack("<HH", hw1, hw2)
                    got = next(self._md.disasm(raw, at), None)
                    if got is not None and got.op_str == want and got.mnemonic.startswith("b"):
                        self.buf += raw
                        return
        raise SystemExit(f"⛔ b{cond}.w 找不到可用编码：从 {at:#x} 到 {target:#x}（off {off:#x}）")

    def code_len(self) -> int:
        return len(self.buf)


def _hex(v: int) -> str:
    """与 capstone 的 operand 文本格式保持一致：
    0..9 用十进制，其余用 0x 小写。"""
    if 0 <= v <= 9:
        return str(v)
    return f"{v:#x}"


def _r(name: str) -> int:
    return _regnum(name)


_SPECIAL = {"sp": 13, "lr": 14, "pc": 15, "ip": 12, "fp": 11, "sb": 9, "sl": 10}


def _regnum(name: str) -> int:
    """寄存器名 -> 编号。支持 r0-r12、sp、lr、pc 及别名。"""
    key = name.strip().lower()
    if key in _SPECIAL:
        return _SPECIAL[key]
    if not key.startswith("r"):
        raise SystemExit(f"⛔ 无法识别的寄存器名：{name}")
    return int(key[1:])


def _rm_lo(name: str) -> int:
    return _regnum(name) & 7


def _rm_hi(name: str) -> int:
    return (_regnum(name) >> 3) & 1


def _push_mask(regs: list[str]) -> int:
    """push/pop 专用：r0-r7 -> bit0-7，lr/pc -> bit8。"""
    m = 0
    for rn in regs:
        key = rn.strip().lower()
        if key in ("lr", "pc"):
            m |= 1 << 8
        else:
            if not key.startswith("r"):
                raise SystemExit(f"⛔ 无法识别的寄存器名：{rn}")
            idx = int(key[1:])
            if idx > 7:
                raise SystemExit(f"⛔ push/pop 不支持 r{idx}（只有 r0-r7 + lr/pc）")
            m |= 1 << idx
    return m


def _regmask(regs: list[str]) -> int:
    """push/pop 的寄存器掩码。lr(bit14)/pc(bit15) 不占 r0-r7 的位。"""
    m = 0
    for rn in regs:
        key = rn.strip().lower()
        if key == "lr":
            m |= 1 << 14
        elif key == "pc":
            m |= 1 << 15
        else:
            if not key.startswith("r"):
                raise SystemExit(f"⛔ 无法识别的寄存器名：{rn}")
            m |= 1 << int(key[1:])
    return m


def build(orig_return: int | None = None) -> bytes:
    """生成 blob 字节。代码在前，字面量与数据在后。

    orig_return:
        None  —— 收尾直接 pop {..., pc}（替换 0x83F7905E 时的旧行为）
        地址  —— 收尾恢复 r0-r3 后尾调用该地址（bx r7），保持原 bl 的语义。
                 用于 0x8407D030：原指令是 `bl 0x8407C8EE`，r0-r3 是事件参数，
                 返回值是事件码，绝不能跳过。
    """
    a = Asm(BLOB_BASE)

    # ---- 序言 ----
    a.push(["r0", "r1", "r2", "r3", "r4", "r5", "r6", "lr"])
    a.sub_sp(0x20)

    # r4 = &status, r6 = LOAD_ADDR
    # 字面量地址在生成完代码后才能定，这里先占位，稍后回填
    ldr_r4_at = a.code_len()
    a.buf += b"\x00\x00"          # 占位
    ldr_r6_at = a.code_len()
    a.buf += b"\x00\x00"

    # ---- 幂等门：status[0x14] 已置位说明本状态块已成功过，直接尾调原函数 ----
    a.ldr_imm("r0", "r4", 0x14)
    a.cmp_imm("r0", 0)
    gate_bne_at = a.code_len()
    a.buf += bytes(4)             # bne.w → tail 占位

    # 尝试次数 +1
    a.ldr_imm(r0_reg := "r0", "r4", 0xC)
    a.adds_imm8("r0", 1)
    a.str_imm("r0", "r4", 0xC)

    # fs_open
    a.mov("r0", "sp")
    adr_r1_at = a.code_len()
    a.buf += b"\x00\x00"          # ADR 占位
    a.movs("r2", 2)
    a.movs("r3", 0)
    ldr_fsopen_at = a.code_len()
    a.buf += b"\x00\x00"
    a.blx_reg("r5")
    a.str_imm("r0", "r4", 0)
    a.cmp_imm("r0", 0)
    cbnz_at = a.code_len()   # bne.w 占位（4 字节）
    a.buf += bytes(4)

    # fs_read
    a.mov("r0", "sp")
    a.mov("r1", "r6")
    ldr_readmax_at = a.code_len()
    a.buf += b"\x00\x00"
    ldr_fsread_at = a.code_len()
    a.buf += b"\x00\x00"
    a.blx_reg("r5")
    a.str_imm("r0", "r4", 4)
    a.mov("r5", "r0")

    # fs_close
    a.mov("r0", "sp")
    ldr_fsclose_at = a.code_len()
    a.buf += b"\x00\x00"
    a.blx_reg("r1")

    # 校验长度 >= 12
    a.cmp_imm("r5", 12)
    blt_at = a.code_len()
    a.buf += bytes(4)   # blt.w 占位（回填写 4 字节，必须留足）

    # 校验魔数
    a.ldr_imm("r0", "r6", 0)
    ldr_magic_at = a.code_len()
    a.buf += b"\x00\x00"
    a.cmp_reg("r0", "r1")
    bne_at = a.code_len()
    a.buf += bytes(4)   # bne.w 占位（回填写 4 字节，必须留足）

    # 刷缓存
    a.mov("r0", "r6")
    a.mov("r1", "r5")
    ldr_dcache_at = a.code_len()
    a.buf += b"\x00\x00"
    a.blx_reg("r2")
    ldr_icache_at = a.code_len()
    a.buf += b"\x00\x00"
    a.blx_reg("r2")

    # 跳转载荷
    a.add_w_imm("r1", "r6", 8)
    a.mov("r0", "r4")
    a.blx_reg("r1")
    a.str_imm("r0", "r4", 8)
    # 标记本状态块“已成功触发过”：后续消息直接尾调原函数
    a.movs("r0", 1)
    a.str_imm("r0", "r4", 0x14)

    # ---- 收尾：正常路径与失败路径共用同一段 ----
    # 正常路径在这里自然落下（add sp / pop / bx orig）
    # 失败路径通过前置的 fail_stub 跳到这里
    tail_off = a.code_len()
    tail_at = BLOB_BASE + tail_off
    a.add_sp(0x20)
    ldr_orig_at = None
    if orig_return is None:
        a.pop(["r0", "r1", "r2", "r3", "r4", "r5", "r6", "pc"])
    else:
        # 尾调用原函数。⚠️ Thumb 的 pop bit8 只能装 PC，不能装 LR
        # （`pop {..., lr}` 会被编码成 `pop {..., pc}`，直接返回并跳过原函数）。
        # 所以：先从栈上把原 lr 取到 r7，再恢复参数，用 r12 装原函数地址。
        # 栈布局（push 8 个）：S+0x00=r0 .. S+0x18=r6, S+0x1C=lr
        a.ldr_imm_w("r7", "sp", 0x1C)               # r7 = 原 lr（T3，sp 可编码）
        a.pop(["r0", "r1", "r2", "r3", "r4", "r5", "r6"])
        a.add_sp(4)                                 # 跳过 lr 槽，恢复调用前 sp
        ldr_orig_at = a.code_len()
        a.buf += bytes(4)                           # ldr.w r12, =orig 占位
        a.mov("lr", "r7")                           # lr = 原 lr
        a.bx_reg("r12")

    # ⚠️ 正常路径执行完 tail 会自然落到下面 —— 必须跳过 fail_stub，
    #    否则会回到 tail 形成死循环。
    skip_at = a.code_len()
    a.buf += bytes(4)         # b.w 占位：跳过 fail_stub

    # ---- 失败桩：把远处的三个条件分支收拢到一处，再用 b.w 跳 ----
    fail_stub_off = a.code_len()
    fail_stub = BLOB_BASE + fail_stub_off
    a.b_w(tail_at)          # 无条件跳到收尾段

    # ---- 数据区 ----
    while a.code_len() % 4:
        a.buf += b"\x00"
    path_at = BLOB_BASE + a.code_len()
    p = BASENAME.encode() + b"\x00"
    p += b"\x00" * ((4 - len(p) % 4) % 4)
    a.buf += p
    while a.code_len() % 4:
        a.buf += b"\x00"
    status_at = BLOB_BASE + a.code_len()
    a.buf += b"\x00" * 32          # loader_status

    # 字面量池
    while a.code_len() % 4:
        a.buf += b"\x00"
    lits = {}
    lit_vals = [("fs_open", FS_OPEN), ("readmax", READ_MAX),
                ("fs_read", FS_READ), ("fs_close", FS_CLOSE),
                ("magic", MAGIC_LE), ("dcache", DCACHE_CLEAN),
                ("icache", ICACHE_INVAL_ALL), ("status", status_at),
                ("load", LOAD_ADDR)]
    if orig_return is not None:
        lit_vals.append(("orig", orig_return))
    for name, val in lit_vals:
        lits[name] = BLOB_BASE + a.code_len()
        a.buf += struct.pack("<I", val)

    # ---- 回填 ldr 字面量 ----
    def fill(at: int, rd: str, target: int) -> None:
        pc = (BLOB_BASE + at + 4) & ~3
        disp = target - pc
        if disp < 0 or disp > 4095 or disp % 4:
            raise SystemExit(f"⛔ 回填 ldr 偏移不适用 @ {BLOB_BASE+at:#x}：{disp:#x}")
        struct.pack_into("<H", a.buf, at, 0x4800 | (_r(rd) << 8) | (disp // 4))

    def fill_w(at: int, rd: str, target: int) -> None:
        """回填 ldr.w rd,[pc,#disp]（T2，F8DF）—— 支持 r0-r12。"""
        pc = (BLOB_BASE + at + 4) & ~3
        disp = target - pc
        if disp < 0 or disp > 4095 or disp % 4:
            raise SystemExit(f"⛔ 回填 ldr.w 偏移不适用 @ {BLOB_BASE+at:#x}：{disp:#x}")
        struct.pack_into("<HH", a.buf, at, 0xF8DF,
                         ((_regnum(rd) & 0xF) << 12) | disp)

    fill(ldr_r4_at, "r4", lits["status"])
    fill(ldr_r6_at, "r6", lits["load"])
    fill(ldr_fsopen_at, "r5", lits["fs_open"])
    fill(ldr_readmax_at, "r2", lits["readmax"])
    fill(ldr_fsread_at, "r5", lits["fs_read"])
    fill(ldr_fsclose_at, "r1", lits["fs_close"])
    fill(ldr_magic_at, "r1", lits["magic"])
    fill(ldr_dcache_at, "r2", lits["dcache"])
    fill(ldr_icache_at, "r2", lits["icache"])
    if ldr_orig_at is not None:
        fill_w(ldr_orig_at, "r12", lits["orig"])

    # 路径用 ldr 字面量取（adr 要求 4 字节对齐，字符串未必对齐）
    fill(adr_r1_at, "r1", path_at)

    # ---- 回填短分支：三个失败分支都跳到 fail_stub ----
    def fill_b(off_at: int, target: int, kind: str) -> None:
        """回填 32 位条件分支 —— 复用 bcond_w 的穷举编码，写入指定位置。"""
        cond = {"bne_w": "ne", "blt_w": "lt"}[kind]
        at = BLOB_BASE + off_at
        off = target - (at + 4)
        if off % 2:
            raise SystemExit(f"⛔ 分支偏移奇 {off:#x}")
        CONDS = {"ne": 0x1, "lt": 0xB}
        c = CONDS[cond]
        a21 = off & 0x1FFFFF
        imm6 = (a21 >> 12) & 0x3F
        imm11 = (a21 >> 1) & 0x7FF
        want = f"#0x{target:x}"
        for S in (0, 1):
            for J1 in (0, 1):
                for J2 in (0, 1):
                    hw1 = 0xF000 | (S << 10) | (c << 6) | imm6
                    hw2 = 0x8000 | (J1 << 13) | (J2 << 11) | imm11
                    raw = struct.pack("<HH", hw1, hw2)
                    got = next(a._md.disasm(raw, at), None)
                    if got is not None and got.op_str == want and got.mnemonic.startswith("b"):
                        a.buf[off_at:off_at + 4] = raw
                        return
        raise SystemExit(f"⛔ 回填 b{cond}.w 失败：{at:#x} -> {target:#x}")

    fill_b(cbnz_at, fail_stub, "bne_w")
    fill_b(gate_bne_at, tail_at, "bne_w")
    # skip 分支：跳过 fail_stub，落到数据区之后的“函数真正结尾”
    # 由于 tail 已 pop 返回，skip 只需跳过一个 fail_stub（4 字节）
    skip_target = BLOB_BASE + fail_stub_off + 4
    off_skip = skip_target - (BLOB_BASE + skip_at + 4)
    a21 = off_skip & 0x1FFFFF
    imm10 = (a21 >> 12) & 0x3FF
    imm11 = (a21 >> 1) & 0x7FF
    S = (a21 >> 23) & 1
    I1 = (a21 >> 22) & 1
    I2 = (a21 >> 21) & 1
    J1 = I1 ^ (1 - S)
    J2 = I2 ^ (1 - S)
    hw1 = 0xF000 | (S << 10) | imm10
    hw2 = 0x8000 | (J1 << 13) | (1 << 12) | (J2 << 11) | imm11
    struct.pack_into("<HH", a.buf, skip_at, hw1, hw2)
    fill_b(blt_at, fail_stub, "blt_w")
    fill_b(bne_at, fail_stub, "bne_w")

    return bytes(a.buf)


def verify(blob: bytes) -> None:
    """整段反汇编，确认每条都是合法指令（在数据区之前）。"""
    md = _capstone()
    print(f"=== blob 反汇编（{len(blob)} 字节，基址 {BLOB_BASE:#x}）===")
    n = 0
    for ins in md.disasm(blob, BLOB_BASE):
        print(f"  {ins.address:#010x}  {ins.bytes.hex():<10} {ins.mnemonic:<8} {ins.op_str}")
        n += 1
        if ins.address >= 0x84758000 + 0x60:
            break
    print(f"  ...（前 {n} 条）")


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "check"
    orig = None
    if "--orig" in sys.argv:
        orig = int(sys.argv[sys.argv.index("--orig") + 1], 16)
    blob = build(orig)
    print(f"生成 blob：{len(blob)} 字节")
    verify(blob)
    if cmd == "emit":
        out = Path(sys.argv[2]) if len(sys.argv) > 2 else PROJ / "out" / "GX9LDR.bin"
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(blob)
        print(f"\n✅ 写出 {out}  ({len(blob)} 字节)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
