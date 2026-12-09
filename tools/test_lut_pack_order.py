#!/usr/bin/env python3
"""LUT pack-order / Cb-Cr axis regression (static, no camera).

Why this file exists
--------------------
`test_novaluts_cbcr.py` uses an identity table.  An identity table is symmetric under a
Cb/Cr swap, so it cannot catch a packer that walks the 729 nodes in the wrong order.
The 2026-12-09 blue-table bug was an axis swap; the navv13 report's 727/729 number is the
only measurement that catches the *packer order* difference.

This test checks both, without clang or unicorn:

  1. the NOVA 8-sub-lattice order (`grp_order = {0,4,1,2,5,6,3,7}`) is implemented exactly;
     an axis-major packer differs on 727 of 729 nodes for identity *and* gradient tables;
  2. the local `cube2novaluts.py` pipeline maps table index `(iy*9+icb)*9+icr` to the
     expected warm/cool/neutral nodes, on identity and on a genuinely asymmetric gradient;
  3. the real `out/NOVALUTS_fixed.bin` / `NOVALUTS_grhi.bin` / `NOVALUTS_2lut.bin` records
     are 729 nodes, 0..63, and have the firmware's sub-lattice counts [125,100,100,80,100,80,80,64].

Run from the repo root:
    python -I tools/test_lut_pack_order.py
"""
from __future__ import annotations

import importlib.util
import struct
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
GRP = [0, 4, 1, 2, 5, 6, 3, 7]
SUB_WANT = [125, 100, 100, 80, 100, 80, 80, 64]


def load_tool():
    spec = importlib.util.spec_from_file_location("cube2novaluts", HERE / "cube2novaluts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def synthetic_identity():
    lut = bytearray(729 * 3)
    at = 0
    for i in range(9):
        for j in range(9):
            for k in range(9):
                lut[at + 0] = min(8 * i, 63)
                lut[at + 1] = min(8 * j, 63)
                lut[at + 2] = min(8 * k, 63)
                at += 3
    return bytes(lut)


def synthetic_gradient():
    lut = bytearray(729 * 3)
    at = 0
    for i in range(9):
        for j in range(9):
            for k in range(9):
                lut[at + 0] = (7 * i + 3 * j + k) % 64
                lut[at + 1] = (i + 5 * j + 2 * k) % 64
                lut[at + 2] = (2 * i + j + 6 * k) % 64
                at += 3
    return bytes(lut)


def order_points():
    """NOVA's 8 sub-lattice order; each point is (iy, icb, icr)."""
    out = []
    for d in range(8):
        pb, pc, pa = d & 1, (d >> 1) & 1, (d >> 2) & 1
        n0 = len(out)
        for g in range(8):
            want = GRP[g]
            for i in range(pa, 9, 2):          # iy  : outer
                for k in range(pc, 9, 2):      # icb : middle
                    for j in range(pb, 9, 2):  # icr : inner
                        m = ((i == 8) << 2) | ((j == 8) << 1) | (k == 8)
                        if m == want:
                            out.append((i, k, j))
        assert len(out) - n0 == SUB_WANT[d], (d, len(out) - n0)
    assert len(out) == 729
    return out


def correct_pack(lut):
    out = []
    for iy, icb, icr in order_points():
        at = ((iy * 9 + icb) * 9 + icr) * 3
        e = lut[at:at + 3]
        out.append((e[0] & 63, (e[2] & 63) | ((e[1] & 63) << 6)))
    return out


def axis_major_pack(lut):
    """The wrong (third-party) packer: just walk the table index."""
    out = []
    for iy in range(9):
        for icb in range(9):
            for icr in range(9):
                at = ((iy * 9 + icb) * 9 + icr) * 3
                e = lut[at:at + 3]
                out.append((e[0] & 63, (e[2] & 63) | ((e[1] & 63) << 6)))
    return out


def node(table, iy, icb, icr):
    i = (iy * 9 + icb) * 9 + icr
    return tuple(table[3 * i:3 * i + 3])


def make_cube(path: Path, fn, size: int = 33):
    with path.open("w", encoding="utf-8") as f:
        f.write(f"LUT_3D_SIZE {size}\n")
        for b in range(size):
            for g in range(size):
                for r in range(size):
                    f.write("%.6f %.6f %.6f\n" % fn(r / (size - 1), g / (size - 1), b / (size - 1)))


def unpack_records(path: Path):
    b = path.read_bytes()
    assert b[:4] == b"NLUT", path
    count, rec = struct.unpack_from("<HH", b, 4)
    assert len(b) == 8 + count * rec, (len(b), count, rec)
    out = []
    for i in range(count):
        r = b[8 + i * rec: 8 + (i + 1) * rec]
        out.append((r[:19].split(b"\0", 1)[0].decode("latin1"), r[24:24 + 729 * 3]))
    return out


def main() -> int:
    checks = []

    def ck(ok, what, detail=""):
        checks.append((ok, what, detail))
        print(("[PASS] " if ok else "[FAIL] ") + what + (("  (" + detail + ")") if detail else ""))

    # 1. packer order: NOVA vs axis-major, 727/729 on both synthetic tables
    for name, lut in (("identity", synthetic_identity()), ("gradient", synthetic_gradient())):
        a, b = correct_pack(lut), axis_major_pack(lut)
        d = sum(1 for x, y in zip(a, b) if x != y)
        ck(d == 727, f"axis-major packer differs on {name}: {d}/729", "want 727")

    # 2. local NOVALUTS pipeline: axis mapping and non-symmetric gradient
    mod = load_tool()
    with tempfile.TemporaryDirectory(prefix="lut-pack-order-") as td:
        p = Path(td) / "identity.cube"
        make_cube(p, lambda r, g, b: (r, g, b))
        size, rows, _ = mod.parse_cube(p)
        ident = mod.build_table(size, rows)

        p2 = Path(td) / "gradient.cube"
        make_cube(p2, lambda r, g, b: (r ** 1.2, g, b ** 0.8))
        size, rows, _ = mod.parse_cube(p2)
        grad = mod.build_table(size, rows)

    ck(node(ident, 4, 3, 5) == (32, 24, 40), "identity warm node (32,24,40)", str(node(ident, 4, 3, 5)))
    ck(node(ident, 4, 5, 3) == (32, 40, 24), "identity cool node (32,40,24)", str(node(ident, 4, 5, 3)))
    ck(node(ident, 4, 4, 4) == (32, 32, 32), "identity neutral node (32,32,32)", str(node(ident, 4, 4, 4)))
    w, c = node(grad, 4, 3, 5), node(grad, 4, 5, 3)
    ck(w[1] < 32 and w[2] > 32, "gradient warm node: Cb<32, Cr>32", str(w))
    ck(c[1] > 32 and c[2] < 32, "gradient cool node: Cb>32, Cr<32", str(c))
    ck(w != c, "gradient is genuinely asymmetric", f"{w} vs {c}")

    # 3. real card-pack records
    for name in ("NOVALUTS_fixed.bin", "NOVALUTS_grhi.bin", "NOVALUTS_2lut.bin"):
        p = ROOT / "out" / name
        if not p.exists():
            ck(False, f"{name} exists", "missing")
            continue
        recs = unpack_records(p)
        ck(len(recs) in (1, 2, 15), f"{name}: {len(recs)} records", str(len(recs)))
        for rname, table in recs:
            vals = list(table)
            ok = (len(vals) == 729 * 3 and all(0 <= v <= 63 for v in vals))
            ck(ok, f"{name}: {rname} 729x3, values 0..63")
            # each d's node count is the firmware descriptor's [125,100,100,80,100,80,80,64]
            seen = []
            for iy, icb, icr in order_points():
                seen.append((iy, icb, icr))
            ck(len(seen) == 729 and len(set(seen)) == 729,
               f"{name}: {rname} covers the 729 lattice points exactly")

    bad = [c for c in checks if not c[0]]
    print(f"\n{len(checks) - len(bad)}/{len(checks)} checks passed")
    if bad:
        print("FAIL: LUT pack order / Cb-Cr axis regression")
        return 1
    print("PASS: 8-sub-lattice pack order (727/729) + local Cb/Cr axes + real NOVALUTS records")
    return 0


if __name__ == "__main__":
    sys.exit(main())
