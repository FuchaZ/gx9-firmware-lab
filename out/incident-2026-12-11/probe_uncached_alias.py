"""方案 D 探测：找 status[0x14] 的 uncached 别名，让幂等门在 D-cache 刷新后存活。

背景（事故记录 §3 #8）：service mode 写 0x847580A8=1 成功、回读 1，但媒体任务启动时
D-cache 刷新把写入冲掉。假设：若写到同一物理地址的 **uncached 别名**，store 直达 RAM，
刷新不会丢。

本脚本只做：
  1. 读 0x847580A8（cached 高位）与若干候选别名；
  2. 写一个测试值到 0x847580A8，读回所有候选，找出“同一物理地址”的别名；
  3. 写测试值到候选 uncached 别名，读回 0x847580A8 / 0x047580A8，确认双向一致；
  4. 恢复原值（0）。
不写 flash、不写 EEPROM、不碰其它地址。

用法（不插卡进 service mode，USB 04DA:2370）：
    py out/incident-2026-12-11/probe_uncached_alias.py
"""
import ctypes
import ctypes.util
import sys
from pathlib import Path

CANDIDATES = [
    Path(r"D:/Python3.1/libusb-1.0.dll"),
    Path(r"D:/Python3.1/Lib/site-packages/libusb_package/libusb-1.0.dll"),
]
_orig = ctypes.util.find_library


def _find(name):
    if "usb" in str(name).lower():
        for p in CANDIDATES:
            if p.exists():
                return str(p)
    return _orig(name)


ctypes.util.find_library = _find
sys.path.insert(0, r"D:/1Agents/LUMIX/未命名项目/usb")
from gx80_policy_probe import LibUSB, read_word, write_word  # noqa: E402

BASE = 0x7580A8
ALIASES = [
    ("0x047580A8 (低位)", 0x047580A8),
    ("0x247580A8", 0x247580A8),
    ("0x447580A8", 0x447580A8),
    ("0x647580A8", 0x647580A8),
    ("0x847580A8 (cached 高位)", 0x847580A8),
    ("0xA47580A8", 0xA47580A8),
    ("0xC47580A8", 0xC47580A8),
    ("0xE47580A8", 0xE47580A8),
]

usb = LibUSB()
try:
    usb.open(0x04DA, 0x2370)
    print("USB 04DA:2370 OK\n")

    def safe_read(addr):
        try:
            return read_word(usb, addr)
        except Exception as e:
            return f"ERR({type(e).__name__})"

    def safe_write(addr, val):
        try:
            write_word(usb, addr, val)
            return True
        except Exception:
            return False

    print("== 1. 只读：各别名当前值 ==")
    for name, addr in ALIASES:
        print(f"  {name:28s} = {safe_read(addr)}")

    orig = safe_read(0x847580A8)
    if not isinstance(orig, int):
        print("\n⛔ 0x847580A8 不可读，无法继续")
        raise SystemExit(1)

    print("\n== 2. 写 cached 0x847580A8 = 0x1234，看哪些别名跟着变 ==")
    if safe_write(0x847580A8, 0x1234):
        for name, addr in ALIASES:
            print(f"  {name:28s} = {safe_read(addr)}")
    else:
        print("  写入失败")

    print("\n== 3. 逐个写候选别名 = 0x5678，回读 0x847580A8 / 0x047580A8 ==")
    for name, addr in ALIASES:
        if addr == 0x847580A8:
            continue
        if not safe_write(addr, 0x5678):
            print(f"  {name:28s} 写入失败")
            continue
        hi = safe_read(0x847580A8)
        lo = safe_read(0x047580A8)
        same = (hi == 0x5678 and lo == 0x5678)
        print(f"  {name:28s} -> hi={hi} lo={lo}  {'✅ 同物理地址' if same else ''}")

    print("\n== 4. 恢复原值 ==")
    safe_write(0x847580A8, orig)
    print(f"  0x847580A8 -> {safe_read(0x847580A8)}（原 {orig}）")
finally:
    usb.close()
