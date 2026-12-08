#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
审计改造包：解密 program，与官方明文逐字节 diff，只允许声明过的差异区。

用法：
    python tools/gx9_audit_pkg.py <pkg> [--allow 运行时地址:长度]...

示例（ldrhook 完整包）：
    python tools/gx9_audit_pkg.py out/packages/GX9_ldrhook.bin \
        --allow 0x84622BAA:64 --allow 0x8407D030:4 --allow 0x84758000:204

判据：
  - 包必须是官方 1.5 底（sha256 由 gx9_patch.check_official 校验）
  - program 解密后 SHA-256 必须与目录项一致
  - 差异块必须完整落在某个 --allow 区间内；否则 exit 1
"""
from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gx9_patch as P  # noqa: E402


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 1
    pkg_path = args[0]
    allow: list[tuple[int, int]] = []
    i = 1
    while i < len(args):
        if args[i] == "--allow" and i + 1 < len(args):
            rt_s, n_s = args[i + 1].split(":")
            allow.append((P.linked(int(rt_s, 16)),
                          int(n_s, 16) if n_s.lower().startswith("0x") else int(n_s)))
            i += 2
        else:
            i += 1

    data = Path(pkg_path).read_bytes()
    # ⚠️ 不能调用 check_official()：那要求整包 sha256 == 官方包，
    # 而审计对象本来就是改造后的包。这里只校验容器身份。
    if data[:4] != b"UPD\0":
        print("⛔ 不是 UPD 包")
        return 1
    if data[0x0C:0x0C + len(P.MODEL)] != P.MODEL:
        print("⛔ 型号不是 MC282")
        return 1
    prog = P.find_program(data)
    raw = data[prog["file_offset"]:prog["file_offset"] + prog["size"]]

    aes5 = P._load_aes5()
    plain = aes5.cbc(raw, bytes.fromhex(P.KEY_HEX), bytes.fromhex(prog["iv"]),
                     encrypt=False, rounds=5)
    got = hashlib.sha256(plain).hexdigest()
    if got != prog["sha256"]:
        print(f"⛔ program 解密后 sha256 不符：{got}")
        return 1

    off_path = P.ROOT / "out" / "fw15" / "program.bin"
    official = off_path.read_bytes()
    if len(official) != len(plain):
        print(f"⛔ 长度不符：官方 {len(official):,} vs 包内 {len(plain):,}")
        return 1

    diffs: list[tuple[int, int]] = []
    i = 0
    while i < len(plain):
        if plain[i] != official[i]:
            j = i
            while j < len(plain) and plain[j] != official[j]:
                j += 1
            diffs.append((i, j - i))
            i = j
        else:
            i += 1

    print(f"包        {pkg_path}")
    print(f"program   {len(plain):,} B  解密 sha256 一致 ✅")
    print(f"差异块    {len(diffs)} 个")
    ok = True
    for d, n in diffs:
        covered = [(a, l) for a, l in allow if a <= d and d + n <= a + l]
        mark = "✅ 允许" if covered else "⛔ 未允许"
        if not covered:
            ok = False
        print(f"  program+{d:#08x}  {n:>5} B  {mark}")
        if covered:
            a, l = covered[0]
            print(f"      落在 allow 区间 program+{a:#08x}..+{a+l:#x}")
    if not ok:
        print("\n⛔ 存在未声明的差异，拒绝")
        return 1
    print("\n✅ 所有差异都在声明区间内")
    return 0


if __name__ == "__main__":
    sys.exit(main())
