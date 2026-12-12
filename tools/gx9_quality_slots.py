"""从 GX9 postboot5 提取「档位资格位索引表」：编号 <-> 档位名。

用法:
    py tools/gx9_quality_slots.py <09_postboot5.bin> [输出.json]

背景与判据见 out/repro-extract-quality-slots-2026-12-12.md。
纯离线，不碰相机。
"""
import re, sys, json, struct
from capstone import Cs, CS_ARCH_ARM, CS_MODE_THUMB

BASE = 0x053B0000          # postboot5 运行时基址（已由多处字面量交叉验证）
p = sys.argv[1]
out = sys.argv[2] if len(sys.argv) > 2 else 'gx9_quality_slots.json'
d = open(p, 'rb').read()
md = Cs(CS_ARCH_ARM, CS_MODE_THUMB)
TARGET = 0x053dcbfc


def s_at(addr, n=180):
    o = addr - BASE
    if not (0 <= o < len(d)):
        return None
    b = d[o:o + n].split(b'\0')[0]
    try:
        s = b.decode('utf-8')
    except UnicodeDecodeError:
        return None
    return s if 'menu_item_id' in s else None


calls = []
for off in range(0, len(d) - 4, 2):
    hw1 = struct.unpack_from('<H', d, off)[0]
    if (hw1 & 0xF800) != 0xF000:
        continue
    hw2 = struct.unpack_from('<H', d, off + 2)[0]
    if (hw2 & 0xD000) != 0xD000:
        continue
    S = (hw1 >> 10) & 1; i10 = hw1 & 0x3FF
    J1 = (hw2 >> 13) & 1; J2 = (hw2 >> 11) & 1; i11 = hw2 & 0x7FF
    I1 = 1 - (J1 ^ S); I2 = 1 - (J2 ^ S)
    imm = (S << 24) | (I1 << 23) | (I2 << 22) | (i10 << 12) | (i11 << 1)
    if S:
        imm -= (1 << 25)
    if ((BASE + off + 4 + imm) & 0xFFFFFFFF) == TARGET:
        calls.append(BASE + off)
print(f'调用点 {len(calls)}')

# 寄存器状态模拟：顺序扫描整段代码，维护 r2 与 r7 的值
state = {'r2': None, 'r7': None}
rows = []
last = 0
for c in calls:
    off = c - BASE
    # 从上一个调用之后开始逐条跟踪指令，更新 r2/r7
    st = max(last, off - 0x400)
    seq = list(md.disasm(d[st:off], BASE + st))
    for q in seq:
        mn, ops = q.mnemonic, q.op_str
        if mn.startswith('mov') and ops.startswith('r2, '):
            m = re.match(r'r2, #(0x[0-9a-fA-F]+|\d+)', ops)
            if m:
                state['r2'] = int(m.group(1), 0)
            elif ops.startswith('r2, r7'):
                state['r2'] = state['r7']
        if mn == 'movw' and ops.startswith('r2, #'):
            try:
                state['r2'] = int(ops.split('#')[1].split(',')[0], 0)
            except Exception:
                pass
        if mn == 'movs' and ops.startswith('r2, #'):
            try:
                state['r2'] = int(ops.split('#')[1].split(',')[0], 0)
            except Exception:
                pass
        # r7
        if mn in ('movw', 'movs') and ops.startswith('r7, #'):
            try:
                state['r7'] = int(ops.split('#')[1].split(',')[0], 0)
            except Exception:
                pass
        if mn.startswith('add') and ops.startswith('r7, r7, #'):
            try:
                state['r7'] = (state['r7'] or 0) + int(ops.split('#')[1].split(',')[0], 0)
            except Exception:
                pass
        if mn == 'adds' and re.match(r'r7, #', ops):
            state['r7'] = (state['r7'] or 0) + int(ops.split('#')[1], 0)
    # 模板串
    tmpl = None
    fw = list(md.disasm(d[off + 4:min(len(d), off + 0x140)], BASE + off + 4))
    for q in fw[:20]:
        tgt = None
        if q.mnemonic.startswith('ldr') and '[pc' in q.op_str:
            m = re.search(r'\[pc, #(0x[0-9a-fA-F]+|\d+)\]', q.op_str)
            if m:
                lit = (((q.address + 4) & ~3) + int(m.group(1), 0)) & 0xFFFFFFFF
                o = lit - BASE
                if 0 <= o <= len(d) - 4:
                    tgt = struct.unpack_from('<I', d, o)[0]
        elif q.mnemonic.startswith('adr'):
            m = re.search(r'#(0x[0-9a-fA-F]+|\d+)', q.op_str)
            if m:
                tgt = ((q.address + 4) & ~3) + int(m.group(1), 0)
        if tgt is not None:
            s = s_at(tgt)
            if s:
                tmpl = s; break
    name = None
    if tmpl:
        mm = re.search(r'id="menu_item_id_([^"]+)"', tmpl)
        name = mm.group(1) if mm else None
    rows.append(dict(id=state['r2'], r7=state['r7'], at=c, name=name, tmpl=(tmpl or '')[:180]))
    last = off + 4

json.dump(rows, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
got = [r for r in rows if r['id'] is not None]
named = [r for r in rows if r['name']]
print(f'拿到 id {len(got)}/{len(rows)}；带模板名 {len(named)}')
print('->', out)
