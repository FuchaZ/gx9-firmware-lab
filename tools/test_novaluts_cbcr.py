#!/usr/bin/env python3
"""Regression test: NOVALUTS 9^3 table must use Cb <- icb and Cr <- icr.

The 2026-12-09 blue-table bug came from swapping those two axes.  An identity
.cube is enough to catch it: the warm node (iy=4, icb=3, icr=5) must be
(Y,Cb,Cr) = (32,24,40); the mirrored cool node must be (32,40,24); neutral
stays (32,32,32).

Run from the repo root:
    python -I tools/test_novaluts_cbcr.py
"""
from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load_tool():
    spec = importlib.util.spec_from_file_location("cube2novaluts", HERE / "cube2novaluts.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def make_identity(path: Path, size: int = 33) -> None:
    with path.open("w", encoding="utf-8") as f:
        f.write(f"LUT_3D_SIZE {size}\n")
        for b in range(size):
            for g in range(size):
                for r in range(size):
                    f.write(f"{r/(size-1):.6f} {g/(size-1):.6f} {b/(size-1):.6f}\n")


def node(table: bytes, iy: int, icb: int, icr: int):
    i = (iy * 9 + icb) * 9 + icr
    return tuple(table[3 * i:3 * i + 3])


def main() -> int:
    mod = load_tool()
    with tempfile.TemporaryDirectory(prefix="novaluts-cbcr-") as td:
        cube = Path(td) / "identity.cube"
        make_identity(cube)
        size, rows, _ = mod.parse_cube(cube)
        table = mod.build_table(size, rows)

    checks = [
        ((4, 3, 5), (32, 24, 40), "warm input (Cb<32, Cr>32)"),
        ((4, 5, 3), (32, 40, 24), "cool input (Cb>32, Cr<32)"),
        ((4, 4, 4), (32, 32, 32), "neutral"),
    ]
    failed = False
    for (iy, icb, icr), want, label in checks:
        got = node(table, iy, icb, icr)
        status = "OK" if got == want else "FAIL"
        print(f"{status} node {(iy, icb, icr)} got {got} want {want}  ({label})")
        failed = failed or got != want
    if failed:
        print("FAIL: NOVALUTS Cb/Cr axes are swapped")
        return 1
    print("PASS: NOVALUTS Cb/Cr axes (warm / cool / neutral)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
