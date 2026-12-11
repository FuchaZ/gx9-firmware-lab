"""Windows 上让 gx80_policy_probe / gx80_usb_probe 找到 libusb-1.0.dll。

用法（读）：
    py run_policy_win.py 0x83F1801A
用法（写）：
    py run_policy_win.py 0x83F1801A 1 --allow-any
"""
import ctypes
import ctypes.util
import sys
from pathlib import Path

CANDIDATES = [
    Path(r"D:/Python3.1/libusb-1.0.dll"),
    Path(r"D:/Python3.1/Lib/site-packages/libusb_package/libusb-1.0.dll"),
]

_orig_find = ctypes.util.find_library


def _find_library(name):
    if "usb" in str(name).lower():
        for p in CANDIDATES:
            if p.exists():
                return str(p)
    return _orig_find(name)


ctypes.util.find_library = _find_library

USBDIR = r"D:/1Agents/LUMIX/未命名项目/usb"
sys.path.insert(0, USBDIR)
import gx80_policy_probe as P  # noqa: E402

sys.argv = ["gx80_policy_probe.py"] + sys.argv[1:]
raise SystemExit(P.main())
