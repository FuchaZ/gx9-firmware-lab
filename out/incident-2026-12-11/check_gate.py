"""检查 gate patch 是否仍在 RAM。

patch 改的是两个字面量：
  0x841e7e6c: 原 0x7f088000 -> 应 0x841e7e32
  0x83f790ec: 原 0x7f093000 -> 应 0x83f78fae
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
from gx80_policy_probe import LibUSB, read_word  # noqa: E402

usb = LibUSB()
try:
    usb.open(0x04DA, 0x2370)
    print("USB OK\n")

    def w32(a):
        return read_word(usb, a) | (read_word(usb, a + 2) << 16)

    lit2 = w32(0x841E7E6C)
    lit1 = w32(0x83F790EC)
    print(f"0x841E7E6C = {lit2:#010x}   (patched 0x841e7e32 / original 0x7f088000)")
    print(f"0x83F790EC = {lit1:#010x}   (patched 0x83f78fae / original 0x7f093000)")
    print()
    print("bit2 状态 0x062191BE =", hex(read_word(usb, 0x062191BE)))
    print()
    if lit2 == 0x841E7E32 and lit1 == 0x83F78FAE:
        print("=> gate patch 仍在 RAM")
    else:
        print("=> gate patch 已丢失（重启/断电清掉了）")
finally:
    usb.close()
