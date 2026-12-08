#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按区域比对改造包与官方明文，证明「只改了该改的地方」。

用法：
    python tools/gx9_pkgdiff.py out/packages/GX9_cube.bin
    python tools/gx9_pkgdiff.py --auto out/packages/GX9_auto.bin
    python tools/gx9_pkgdiff.py --auto-stub out/packages/GX9_auto_stage1.bin
        # auto-stage1：cube 站点=stage1 空桩，0x83F79020=等价转发桩（共 5 处）
"""
import hashlib
import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
sys.path.insert(0, str(ROOT / ".nova-src" / "installer" / "gx80inst"))
sys.path.insert(0, str(ROOT / ".nova-src" / "installer" / "project"))

import gx9_patch as P  # noqa: E402

PROGRAM_RUNTIME = 0x83E80000


def main() -> int:
    argv = [a for a in sys.argv[1:] if not a.startswith("--")]
    auto = "--auto" in sys.argv
    auto_stub = "--auto-stub" in sys.argv
    pkg_path = Path(argv[0] if argv else
                    ROOT / "out" / "packages" /
                    ("GX9_auto.bin" if auto else
                     "GX9_auto_stage1.bin" if auto_stub else "GX9_cube.bin"))
    official = P.PKG.read_bytes()
    P.check_official(official)
    mod = pkg_path.read_bytes()
    if len(mod) != len(official):
        print(f"⛔ 长度不同：{len(mod)} vs {len(official)}")
        return 1

    aes5 = P._load_aes5()
    key = bytes.fromhex(P.KEY_HEX)
    prog_off = P.find_program(official)["file_offset"]
    prog_size = P.find_program(official)["size"]

    # 官方明文
    rec_off = P.find_program(official)
    official_plain = aes5.cbc(official[prog_off:prog_off + prog_size], key,
                              bytes.fromhex(rec_off["iv"]), encrypt=False, rounds=5)
    # 改造包明文。注意：目录里的 sha256 字段是针对**明文**的
    # （gx9_patch.py 造包时 `hashlib.sha256(new_plain)` 写回目录），
    # 不是针对密文 —— 先解密再校验。
    rec_mod = P.find_program(mod)
    mod_plain = aes5.cbc(mod[prog_off:prog_off + prog_size], key,
                         bytes.fromhex(rec_mod["iv"]), encrypt=False, rounds=5)
    if hashlib.sha256(mod_plain).hexdigest() != rec_mod["sha256"]:
        print(f"⛔ 改造包目录 SHA-256 与解出的明文不符\n"
              f"   目录 {rec_mod['sha256'][:32]}…\n"
              f"   实解 {hashlib.sha256(mod_plain).hexdigest()[:32]}…")
        return 1

    print(f"=== {pkg_path.name} vs 官方明文"
          f"（{'auto' if auto else 'cube'} 模式）===")
    print(f"  program  {len(official_plain):,} B")
    print(f"  官方 sha256 {hashlib.sha256(official_plain).hexdigest()[:32]}…")
    print(f"  改造 sha256 {hashlib.sha256(mod_plain).hexdigest()[:32]}…")

    # 逐字节找出所有差异块
    diffs = []
    i = 0
    n = len(official_plain)
    while i < n:
        if official_plain[i] != mod_plain[i]:
            j = i
            while j < n and official_plain[j] != mod_plain[j]:
                j += 1
            diffs.append((i, j - i))
            i = j
        else:
            i += 1

    print(f"\n  差异块 {len(diffs)} 处，共 {sum(l for _o, l in diffs):,} 字节")
    for off, ln in diffs:
        rt = PROGRAM_RUNTIME + off
        print(f"    program+{off:#08x}  运行时 {rt:#010x}  {ln:>6,} B")

    # 把差异归到预期区域
    site_rt = P.SITE_HOOK_RT_AUTO if auto else P.SITE_HOOK_RT
    regions = [
        ("公钥", P.linked(P.SITE_PUBKEY_RT), 64),
        ("A 站点 hook", P.linked(site_rt), 4),
    ]
    if auto_stub:
        # auto-stage1：A 站点保留 stage1 空桩，0x83F79020 改到等价转发桩
        # 这两个区域更具体，必须排在 loader blob 的大窗口之前
        regions.append(("auto 站点 hook", P.linked(P.SITE_HOOK_RT_AUTO), 4))
        regions.append(("auto 转发桩", P.linked(P.SITE_AUTO_STUB_RT), P.AUTO_STUB_MAX))
    regions.append(("loader blob", P.linked(P.SITE_BLOB_RT), 0x20000))
    print("\n  区域归属：")
    exp = {name: 0 for name, _s, _n in regions}
    unexpected = 0
    for off, ln in diffs:
        hit = None
        for name, start, size in regions:
            if start <= off < start + size:
                hit = name
                break
        if hit:
            exp[hit] += ln
            print(f"    ✅ program+{off:#08x} ({ln} B) → {hit}")
        else:
            unexpected += ln
            print(f"    ❌ program+{off:#08x} ({ln} B) → **区域外**")

    print(f"\n  " + " / ".join(f"{k} {v:,} B" for k, v in exp.items())
          + f" / 区域外 {unexpected:,} B")

    # blob 内容与对应形态逐字节比对
    blob_off = P.linked(P.SITE_BLOB_RT)
    if auto_stub:
        # stage1 形态：blob 只有 4 字节空桩（bx lr = 70 47），其余保持官方 FF
        n_blob = 4
        got = mod_plain[blob_off:blob_off + n_blob]
        same = got == bytes.fromhex("70470000")
        print(f"  loader blob = stage1 空桩（bx lr）: "
              f"{'✅' if same else '❌'}（{got.hex()}）")
    else:
        chain = ROOT / "out" / ("GX9AUTO.bin" if auto else "GX9CUBE.bin")
        n_blob = chain.stat().st_size
        same = mod_plain[blob_off:blob_off + n_blob] == chain.read_bytes()
        print(f"  blob 与 out/{chain.name} 一致: {'✅' if same else '❌'}"
              f"（{n_blob:,} B）")
    # blob 之后的 256 B 必须仍是官方内容
    after = mod_plain[blob_off + n_blob:blob_off + n_blob + 256]
    after_ok = after == official_plain[blob_off + n_blob:blob_off + n_blob + 256]
    print(f"  blob 尾部之后 256 B 仍为官方内容: {'✅' if after_ok else '❌'}")

    ok = unexpected == 0 and same and after_ok
    hit = sum(1 for v in exp.values() if v)
    print("\n" + (f"✅ 改动范围完全符合预期（{hit} 个区域命中）"
                  if ok else "❌ 有区域外改动"))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
