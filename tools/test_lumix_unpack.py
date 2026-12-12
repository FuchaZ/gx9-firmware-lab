#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""tools/lumix_unpack.py 的离线自检（不碰相机、不写仓库）。

判据：
  1. 机型字必须按 NUL 结尾变长读取 —— 回归 `MC262` 被截成 `MC26` 的 bug；
  2. 内置密钥表必须覆盖 GX9 / GX80 / G80 三台姊妹机；
  3. 用**真实官方便件**解一次，BAD 必须为 0（固件不在仓库时跳过，不判失败）。

用法：
    py tools/test_lumix_unpack.py
    py tools/test_lumix_unpack.py --fixtures <包含 GX80_V13.bin 的目录>
"""
from __future__ import annotations

import hashlib
import io
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))

import lumix_unpack as LU  # noqa: E402


def _fake_upd(model: str, entries: list[tuple[str, int, int]]) -> bytes:
    """造一个最小 UPD：仅目录区 + 直接放原始字节（flags=2 明文，不走 AES）。"""
    head = bytearray(0x2EC + 0x5C * len(entries))
    head[0:4] = LU.MAGIC
    head[0x0C:0x0C + len(model)] = model.encode()
    struct.pack_into("<I", head, 0x2E8, len(entries))
    blobs = []
    cursor = 0
    for i, (name, flags, size) in enumerate(entries):
        payload = bytes((i * 7 + j) & 0xFF for j in range(size))  # 确定性内容
        rel = cursor
        blobs.append(payload)
        cursor += size
        digest = hashlib.sha256(payload).digest()
        LU.ENTRY.pack_into(head, 0x2EC + i * 0x5C,
                           name.encode(), rel, size, 0, flags, digest, b"\0" * 16, b"\0" * 16)
    return bytes(head) + b"\0" * (512 - len(head) % 512 if len(head) % 512 else 0) + b"".join(blobs)


def check_model_name() -> None:
    """回归：机型字必须完整读出 5 字符的 `MC262`，不能被截成 4 字符。"""
    data = _fake_upd("MC262", [("probe", 2, 64)])
    model, ents = LU.records(data)
    assert model == "MC262", f"机型字读错：{model!r}（期望 'MC262'）"
    assert len(ents) == 1 and ents[0]["name"] == "probe", ents
    print(f"  [OK] 机型字变长读取：{model!r}，目录项 {len(ents)}")


def check_keys() -> None:
    """内置密钥表必须覆盖三台姊妹机。"""
    for m in ("MC282", "MC262", "MC361"):
        assert m in LU.MODEL_KEYS, f"内置密钥表缺少 {m}"
    for m, (name, k) in LU.MODEL_KEYS.items():
        assert len(k) == 32 and all(c in "0123456789abcdef" for c in k), f"{m} 密钥格式不对：{k}"
        assert name, f"{m} 缺少机型名"
    print(f"  [OK] 内置密钥表：{', '.join(LU.MODEL_KEYS)}")


def check_explicit_key() -> None:
    """--key 解析：接受 0x 前缀，拒绝长度不对的。"""
    k, src = LU.resolve_key("MC262", "0x" + "a" * 32)
    assert k == "a" * 32 and src == "--key", (k, src)
    try:
        LU.resolve_key("MC262", "abcd")
    except SystemExit:
        pass
    else:
        raise AssertionError("长度不对的 --key 应当被拒绝")
    print("  [OK] --key 解析（0x 前缀 / 长度校验）")


def check_real_fixture(fixtures: Path | None) -> bool:
    """真机固件解一次：BAD 必须为 0。找不到夹具则跳过。"""
    candidates = []
    if fixtures:
        candidates.append(fixtures / "GX80_V13.bin")
    candidates.append(ROOT / "firmware" / "GX9__V15.bin")
    pkg = next((p for p in candidates if p.is_file()), None)
    if pkg is None:
        print("  [skip] 真实固件夹具不在本机，跳过端到端解密（不算失败）")
        return True

    data = pkg.read_bytes()
    model, ents = LU.records(data)
    key_hex, src = LU.resolve_key(model, None)
    aes5 = LU.load_aes5()
    key = bytes.fromhex(key_hex)
    ok = bad = 0
    for e in ents:
        if e["size"] == 0:
            continue
        raw = data[e["file_offset"]:e["file_offset"] + e["size"]]
        plain = aes5.cbc(raw, key, bytes.fromhex(e["iv"]), encrypt=False, rounds=5) \
            if e["flags"] == 3 else raw
        if hashlib.sha256(plain).hexdigest() == e["sha256"]:
            ok += 1
        else:
            bad += 1
    assert bad == 0, f"{pkg.name} 有 {bad} 项 SHA-256 不符（密钥或包有问题）"
    assert ok > 0, "没有解出任何组件"
    print(f"  [OK] 端到端解密 {pkg.name}（{model}，{src}）：OK={ok} BAD=0")
    return True


def main() -> int:
    fixtures = None
    if "--fixtures" in sys.argv:
        fixtures = Path(sys.argv[sys.argv.index("--fixtures") + 1])
    print("lumix_unpack 自检：")
    check_model_name()
    check_keys()
    check_explicit_key()
    check_real_fixture(fixtures)
    print("全部通过。")
    return 0


if __name__ == "__main__":
    sys.exit(main())
