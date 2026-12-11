"""直接写原 status 结构的 status[0x14] = 1，让 loader 幂等门放行。

loader 序言（0x84758000）：
  0x84758004  ldr r4, =0x84758094      (&status，blast 内数据区)
  0x84758008  ldr r0, [r4, #0x14]      -> 读 0x847580A8
  0x8475800c  bne.w tail               -> 非 0 直接尾调，不碰 fs_open

上一次只改字面量（0x847580D0）无效，说明 hook 读到的仍是原 &status。
这次直接写 0x847580A8 = 1。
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

STATUS = 0x84758094
FLAG = STATUS + 0x14          # 0x847580A8
LIT = 0x847580D0

usb = LibUSB()
try:
    usb.open(0x04DA, 0x2370)
    print("USB OK\n")

    def w32(a):
        return read_word(usb, a) | (read_word(usb, a + 2) << 16)

    print(f"status 结构 {STATUS:#010x} 前 0x20 字节:")
    for off in range(0, 0x20, 2):
        print(f"  +{off:#04x} = {read_word(usb, STATUS + off):#06x}")

    print(f"\n字面量 {LIT:#010x} = {w32(LIT):#010x}")

    before = read_word(usb, FLAG)
    print(f"status[0x14] {FLAG:#010x} 当前 = {before:#06x}")

    write_word(usb, FLAG, 1)
    after = read_word(usb, FLAG)
    print(f"写入 1 -> 回读 {after:#06x}")
    print()
    if after == 1:
        print("=> status[0x14] = 1 已就位，hook 应直接尾调、不读卡")
    else:
        print("=> 写入未生效")
finally:
    usb.close()
