"""让 hook 的幂等门直接放行，使它不读卡、不崩。

loader 0x84758000 的序言：
  0x84758004  ldr r4, [pc, #0xc8]   -> 字面量在 0x847580D0，值 = &status
  0x84758008  ldr r0, [r4, #0x14]   -> status[0x14]
  0x8475800c  bne.w tail            -> 非 0 就跳过全部读卡逻辑

做法：
  1) 在 RAM 0x04758014 写 1（payload 加载区尾部，本固件无 stub，空闲）
  2) 把 0x847580D0 的字面量改成 0x04758000
  => hook 执行时 r4=0x04758000, [r4+0x14]=1 -> 直接尾调原函数，不碰 fs_open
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

LIT = 0x847580D0          # &status 字面量
FAKE = 0x04758000         # 假 status 结构
FAKE_FLAG = FAKE + 0x14   # 幂等门读的位置

usb = LibUSB()
try:
    usb.open(0x04DA, 0x2370)
    print("USB OK\n")

    def w32(a):
        return read_word(usb, a) | (read_word(usb, a + 2) << 16)

    before = w32(LIT)
    print(f"字面量 {LIT:#010x} 当前 = {before:#010x}   (期望 0x84758094 = &status)")

    # 1) 假 status[0x14] = 1
    write_word(usb, FAKE_FLAG, 1)
    got_flag = read_word(usb, FAKE_FLAG)
    print(f"写 {FAKE_FLAG:#010x} = 1 -> 回读 {got_flag:#06x}")

    # 2) 改字面量 -> 0x04758000（低半字先写）
    write_word(usb, LIT + 2, 0x0475)     # 高半字
    write_word(usb, LIT, 0x8000)         # 低半字
    after = w32(LIT)
    print(f"写 {LIT:#010x} = {after:#010x}   (期望 0x04758000)")

    print()
    if after == FAKE and got_flag == 1:
        print("=> 幂等门已强制放行：hook 将跳过 fs_open，插卡不应再崩")
    else:
        print("=> 未生效，需要换方案")
finally:
    usb.close()
