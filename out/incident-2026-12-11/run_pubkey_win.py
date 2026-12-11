"""Windows 上让 usb/gx9_pubkey.py 找到 libusb-1.0.dll 并执行。

用法：
    py run_pubkey_win.py --inspect
    py run_pubkey_win.py --apply
    py run_pubkey_win.py --restore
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
import gx9_pubkey as P  # noqa: E402

sys.argv = ["gx9_pubkey.py"] + sys.argv[1:]
raise SystemExit(P.main())
