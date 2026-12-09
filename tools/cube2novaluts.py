# -*- coding: utf-8 -*-
"""cube2novaluts.py -- pack 33x33x33 .cube files into NOVALUTS.BIN (9x9x9 YCbCr, 6 bit).

Format (from feat.c:605-614 and feat.c:692):
  header 8 B : 'N','L','U','T', count_u16_le, LUT_REC_u16_le (2212)
  record 2212 B: +0..18 name (19 B, NUL padded), +20 group, +24 729x3 table bytes
The table entry order is our own: (iy*9 + icb)*9 + icr, each channel 0..63,
chroma neutral = 32.  That is what lut3d.h expects.

The 9 lattice inputs are 8-bit codes 32*n (n = 8 -> 255), exactly as lut3d.h documents:
  Y  = 32*n            (clipped 255)
  Cb = 128 + 32*(n-4)  (clipped 0..255)
  Cr = same as Cb
A node is converted to RGB (BT.601 full range), sampled in the 33^3 cube
(trilinear, domain mapped), converted back to YCbCr and quantised with
floor(v/4 + 0.5) -> 0..63.

usage: python tools/cube2novaluts.py <cube_dir> <out_file>
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

LUT_REC = 2212
NODES = 729


def parse_cube(path: Path):
    size = None
    rows = []
    title = None
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        if s.upper().startswith("TITLE"):
            title = s[5:].strip().strip('"')
            continue
        if s.upper().startswith("LUT_3D_SIZE"):
            size = int(s.split()[1])
            continue
        if s.upper().startswith(("DOMAIN_MIN", "DOMAIN_MAX", "LUT_1D_SIZE")):
            continue
        parts = s.split()
        if len(parts) == 3:
            rows.append((float(parts[0]), float(parts[1]), float(parts[2])))
    if size is None:
        raise SystemExit(f"{path}: no LUT_3D_SIZE")
    if len(rows) != size ** 3:
        raise SystemExit(f"{path}: {len(rows)} rows, expected {size ** 3}")
    return size, rows, title


def sample_cube(size: int, rows, r: float, g: float, b: float):
    """trilinear sample of a .cube (R fastest, then G, then B), values in 0..1, domain 0..1."""
    def pos(v):
        x = max(0.0, min(1.0, v)) * (size - 1)
        i = int(x)
        if i >= size - 1:
            return size - 2, 0.0
        return i, x - i

    ri, rf = pos(r)
    gi, gf = pos(g)
    bi, bf = pos(b)

    def at(i, j, k):
        return rows[(k * size + j) * size + i]

    out = [0.0, 0.0, 0.0]
    for c in range(3):
        c000 = at(ri, gi, bi)[c]
        c100 = at(ri + 1, gi, bi)[c]
        c010 = at(ri, gi + 1, bi)[c]
        c110 = at(ri + 1, gi + 1, bi)[c]
        c001 = at(ri, gi, bi + 1)[c]
        c101 = at(ri + 1, gi, bi + 1)[c]
        c011 = at(ri, gi + 1, bi + 1)[c]
        c111 = at(ri + 1, gi + 1, bi + 1)[c]
        c00 = c000 + (c100 - c000) * rf
        c10 = c010 + (c110 - c010) * rf
        c01 = c001 + (c101 - c001) * rf
        c11 = c011 + (c111 - c011) * rf
        c0 = c00 + (c10 - c00) * gf
        c1 = c01 + (c11 - c01) * gf
        out[c] = c0 + (c1 - c0) * bf
    return out


def ycbcr_to_rgb(y: float, cb: float, cr: float):
    r = y + 1.402 * (cr - 128.0)
    g = y - 0.344136 * (cb - 128.0) - 0.714136 * (cr - 128.0)
    b = y + 1.772 * (cb - 128.0)
    return (max(0.0, min(255.0, r)),
            max(0.0, min(255.0, g)),
            max(0.0, min(255.0, b)))


def rgb_to_ycbcr(r: float, g: float, b: float):
    y = 0.299 * r + 0.587 * g + 0.114 * b
    cb = 128.0 - 0.168736 * r - 0.331264 * g + 0.5 * b
    cr = 128.0 + 0.5 * r - 0.418688 * g - 0.081312 * b
    return (max(0.0, min(255.0, y)),
            max(0.0, min(255.0, cb)),
            max(0.0, min(255.0, cr)))


def quant(v: float) -> int:
    q = int(v / 4.0 + 0.5)
    return 0 if q < 0 else 63 if q > 63 else q


def lattice_code(n: int) -> float:
    """8-bit code of lattice index n, per lut3d.h."""
    return 255.0 if n == 8 else 32.0 * n


def build_table(size: int, rows) -> bytes:
    out = bytearray(NODES * 3)
    for iy in range(9):
        for icb in range(9):
            for icr in range(9):
                y = lattice_code(iy)
                # Cb follows the middle axis (icb), Cr the inner axis (icr).
                # Swapping these two was the 2026-12-09 blue-table bug.
                cb = 128.0 + 32.0 * (icb - 4)
                cr = 128.0 + 32.0 * (icr - 4)
                cb = max(0.0, min(255.0, cb))
                cr = max(0.0, min(255.0, cr))
                r, g, b = ycbcr_to_rgb(y, cb, cr)
                sr, sg, sb = sample_cube(size, rows, r / 255.0, g / 255.0, b / 255.0)
                oy, ocb, ocr = rgb_to_ycbcr(sr * 255.0, sg * 255.0, sb * 255.0)
                n = (iy * 9 + icb) * 9 + icr
                out[3 * n] = quant(oy)
                out[3 * n + 1] = quant(ocb)
                out[3 * n + 2] = quant(ocr)
    return bytes(out)


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    cube_dir = Path(sys.argv[1])
    out_path = Path(sys.argv[2])
    cubes = sorted(cube_dir.glob("*.cube"))
    if not cubes:
        raise SystemExit(f"no .cube under {cube_dir}")

    records = []
    for p in cubes:
        size, rows, title = parse_cube(p)
        if size != 33:
            print(f"skip {p.name}: LUT_3D_SIZE {size} (expected 33)")
            continue
        name = p.stem[:19].encode("ascii", "replace")
        rec = bytearray(LUT_REC)
        rec[0:len(name)] = name
        rec[20] = 11                     # LUT_GROUP_CARD: card LUTs
        table = build_table(size, rows)
        rec[24:24 + len(table)] = table
        records.append(bytes(rec))
        print(f"packed {p.name:28s} -> {name.decode():20s} ({len(table)} B table)")

    hdr = b"NLUT" + struct.pack("<HH", len(records), LUT_REC)
    out_path.write_bytes(hdr + b"".join(records))
    print(f"\n{out_path}: {out_path.stat().st_size} B, {len(records)} LUTs")
    return 0


if __name__ == "__main__":
    sys.exit(main())
