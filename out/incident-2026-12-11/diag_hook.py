"""Service mode 下只读关键地址，确认当前固件形态。

重点：
  0x8407CF9A  新 hook（应为 dbf231f0 = bl 0x84758000）
  0x8407D030  旧 hook（官方应为 fff75dfc = bl 0x8407C8EE）
  0x84758000  loader 头（我的 220 B loader 起点）
  0x83F60000  版本区（应为 51 01 54 01 = 0x0154）
  三键门      0x062191B5 / 0x062191BE / 0x05ECA8D0
"""
import ctypes
import ctypes.util
import os
import sys
from pathlib import Path

_orig = ctypes.util.find_library

# 可移植：先看环境变量，再看系统能不能自己找到，最后接受裸文件名（交给系统搜索 PATH）。
# 不再写死任何本机盘符 —— 换一台机器只要设 GX80_LIBUSB 即可。
CANDIDATES = []
if os.environ.get("GX80_LIBUSB"):
    CANDIDATES.append(Path(os.environ["GX80_LIBUSB"]))
_sys_dll = _orig("usb-1.0")
if _sys_dll:
    CANDIDATES.append(Path(_sys_dll))
CANDIDATES.append(Path("libusb-1.0.dll"))


def _find(name):
    if "usb" in str(name).lower():
        for p in CANDIDATES:
            if p.exists():
                return str(p)
    return _orig(name)


ctypes.util.find_library = _find
sys.path.insert(0, str(Path(__file__).resolve().parents[2]) + "/usb")
from gx80_policy_probe import LibUSB, read_word  # noqa: E402

usb = LibUSB()
try:
    usb.open(0x04DA, 0x2370)
    print("USB 04DA:2370 OK\n")

    def w32(addr):
        lo = read_word(usb, addr)
        hi = read_word(usb, addr + 2)
        return lo | (hi << 16)

    def block(addr, n):
        out = bytearray()
        for i in range(0, n, 2):
            out += read_word(usb, addr + i).to_bytes(2, "little")
        return bytes(out)

    print(f"新hook 0x8407CF9A = {w32(0x8407CF9A):08x}   (期望 dbf231f0)")
    print(f"旧hook 0x8407D030 = {w32(0x8407D030):08x}   (官方 fff75dfc)")
    print(f"loader 0x84758000 = {block(0x84758000, 16).hex()}")
    print(f"版本区 0x83F60000 = {block(0x83F60000, 16).hex()}")
    print()
    print(f"门 bit5 0x062191B5 = {read_word(usb, 0x062191B5):#06x}  (1=放行)")
    print(f"门 bit2 0x062191BE = {read_word(usb, 0x062191BE):#06x}  (1=放行)")
    print(f"门镜像 0x05ECA8D0 = {read_word(usb, 0x05ECA8D0):#06x}  (bit0=1 放行)")
finally:
    usb.close()
