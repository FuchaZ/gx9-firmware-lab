#!/usr/bin/env python3
"""GX9 rootfs 读取工具 — SquashFS 4.0 + LZO

用法：
    python tools/sqfs_read.py out/mem/rootfs_full.sqfs list
    python tools/sqfs_read.py out/mem/rootfs_full.sqfs tree
    python tools/sqfs_read.py out/mem/rootfs_full.sqfs cat /etc/inittab
"""
from __future__ import annotations

import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lzo1x import lzo1x_decompress, LzoError  # noqa: E402

TYPE = {1: "dir", 2: "file", 3: "sym", 4: "blk", 5: "chr", 6: "fifo",
        7: "sock", 8: "ldir", 9: "lfile", 10: "lsym", 11: "lblk",
        12: "lchr", 13: "lfifo", 14: "lsock"}


class Squash:
    def __init__(self, path):
        self.d = Path(path).read_bytes()
        d = self.d
        u32 = lambda o: struct.unpack_from("<I", d, o)[0]
        u64 = lambda o: struct.unpack_from("<Q", d, o)[0]
        assert d[0:4] == b"hsqs", "不是 SquashFS"
        self.inodes = u32(4)
        self.block_size = u32(12)
        self.fragments = u32(16)
        self.compression = struct.unpack_from("<H", d, 20)[0]
        self.root_inode = u64(32)
        self.bytes_used = u64(40)
        self.id_start = u64(48)
        self.inode_table = u64(64)
        self.dir_table = u64(72)
        self.frag_table = u64(80)
        self.lookup_table = u64(88)
        self._block_cache = {}

    def _comp_name(self):
        return {1: "gzip", 2: "lzma", 3: "lzo", 4: "xz", 5: "lz4", 6: "zstd"}.get(self.compression, "?")

    # ---------- 元数据块 ----------
    def read_meta_block(self, table, offset):
        """读 table 中 offset 处的元数据块，返回 (解压后bytes, 下一块相对offset)"""
        key = (table, offset)
        if key in self._block_cache:
            return self._block_cache[key]
        d = self.d
        pos = table + offset
        hdr = struct.unpack_from("<H", d, pos)[0]
        size = hdr & 0x7FFF
        raw = d[pos + 2:pos + 2 + size]
        if hdr & 0x8000:
            data = raw
        else:
            try:
                data = lzo1x_decompress(raw)
            except LzoError:
                data = b""
        res = (data, offset + 2 + size)
        self._block_cache[key] = res
        return res

    def meta_read(self, table, block_off, inner, count):
        """从 (block_off, inner) 起读 count 字节，跨块拼接"""
        out = bytearray()
        cur = block_off
        pos = inner
        while len(out) < count:
            data, nxt = self.read_meta_block(table, cur)
            if not data:
                break
            out += data[pos:]
            cur = nxt
            pos = 0
        return bytes(out[:count])

    # ---------- inode ----------
    def inode(self, ref):
        blk = ref >> 16
        inner = ref & 0xFFFF
        head = self.meta_read(self.inode_table, blk, inner, 16)
        if len(head) < 16:
            return None
        itype, mode, uid, gid, mtime, ino = struct.unpack_from("<HHHHII", head, 0)
        rec = dict(itype=itype, type=TYPE.get(itype, f"?{itype}"),
                   mode=mode, uid=uid, gid=gid, mtime=mtime, ino=ino)
        if itype in (1, 8):
            body = self.meta_read(self.inode_table, blk, inner + 16, 16)
            if len(body) >= 16:
                sb, nlink, fsize, doff, parent = struct.unpack_from("<IIHHI", body, 0)
                rec.update(dblock=sb, doff=doff, size=fsize, nlink=nlink)
        elif itype in (2, 9):
            body = self.meta_read(self.inode_table, blk, inner + 16, 16)
            if len(body) >= 16:
                bs, frag, foff, fsize = struct.unpack_from("<IIII", body, 0)
                rec.update(start=bs, frag=frag, foff=foff, size=fsize)
        elif itype in (3, 10):
            body = self.meta_read(self.inode_table, blk, inner + 16, 8)
            if len(body) >= 8:
                nlink, tsize = struct.unpack_from("<II", body, 0)
                rec.update(size=tsize)
                # symlink 目标紧跟在 inode 后
                rec["target"] = self.meta_read(self.inode_table, blk, inner + 24, tsize).decode("latin1", "replace")
        return rec

    # ---------- 目录 ----------
    def dirents(self, rec):
        if "dblock" not in rec:
            return []
        total = rec["size"] - 3
        if total <= 0:
            return []
        raw = self.meta_read(self.dir_table, rec["dblock"], rec["doff"], total)
        out = []
        p = 0
        while p + 12 <= len(raw):
            count, sblk, ibase = struct.unpack_from("<III", raw, p)
            p += 12
            # 实测：GX9 的 squashfs 里 count 字段 = 实际项数 - 1
            # （root 3 项对应 count=2）。用运行计数 + 长度双重保护。
            if count > 60000:
                break
            n_here = 0
            for _ in range(count + 1):
                if p + 8 > len(raw):
                    return out
                off, delta, itype, nsize = struct.unpack_from("<HhHH", raw, p)
                if not (1 <= itype <= 14) or nsize > 255:
                    return out
                p += 8
                if p + nsize + 1 > len(raw):
                    return out
                nm = raw[p:p + nsize + 1].rstrip(b"\x00").decode("latin1", "replace")
                p += nsize + 1
                out.append((nm, TYPE.get(itype, itype), (sblk << 16) | off))
                n_here += 1
            if p >= len(raw):
                break
        return out

    # ---------- 文件内容 ----------
    def read_file(self, rec):
        """读取文件数据（支持压缩块与 fragment）"""
        if "start" not in rec:
            return b""
        d = self.d
        size = rec["size"]
        fidx = rec["frag"]
        foff = rec["foff"]
        out = bytearray()

        # 目录 inode 里 start 是绝对偏移；数据块不含块头（大小固定 block_size，最后一块除外）
        pos = rec["start"]
        remaining = size
        if fidx != 0xFFFFFFFF:
            # 有 fragment：前面是完整块
            full_blocks = size // self.block_size
            last = size % self.block_size
            if last or full_blocks == 0:
                pass
            n_full = size // self.block_size
            if n_full and (size % self.block_size) == 0:
                n_full -= 1
            for _ in range(n_full):
                blk = d[pos:pos + self.block_size]
                pos += self.block_size
                out += self._decompress_fileblock(blk)
            # 剩余在 fragment 里
            return bytes(out) + self._read_fragment(fidx, foff, size - len(out))
        else:
            while remaining > 0:
                take = min(self.block_size, remaining)
                blk = d[pos:pos + take]
                pos += take
                out += self._decompress_fileblock(blk)
                remaining -= take
        return bytes(out)

    def _decompress_fileblock(self, blk):
        if not blk:
            return b""
        try:
            return lzo1x_decompress(blk)
        except LzoError:
            return blk     # 可能未压缩

    def _read_fragment(self, idx, off, length):
        d = self.d
        # fragment 表：每个 16 字节 {u64 start, u32 size, u32 unused}
        ent = self.frag_table + idx * 16
        start, fsize, _ = struct.unpack_from("<QII", d, ent)
        blk = d[start:start + fsize]
        data = self._decompress_fileblock(blk)
        return data[off:off + length]


def main():
    if len(sys.argv) < 3:
        print(__doc__)
        return 1
    path = sys.argv[1]
    cmd = sys.argv[2]
    fs = Squash(path)
    print(f"{path}")
    print(f"  inodes={fs.inodes} block={fs.block_size} comp={fs._comp_name()} "
          f"bytes_used={fs.bytes_used:,}\n")

    if cmd == "tree":
        def walk(ref, prefix="", depth=0, maxd=5):
            if depth > maxd:
                return
            rec = fs.inode(ref)
            if not rec:
                return
            for nm, t, iref in fs.dirents(rec):
                sub = fs.inode(iref)
                if t in ("dir", "ldir"):
                    print(f"{prefix}{nm}/")
                    walk(iref, prefix + "  ", depth + 1, maxd)
                elif t in ("file", "lfile"):
                    sz = sub["size"] if sub else 0
                    print(f"{prefix}{nm}  [{sz:,}]")
                elif t in ("sym", "lsym"):
                    tgt = sub.get("target", "") if sub else ""
                    print(f"{prefix}{nm} -> {tgt}")
        walk(fs.root_inode)

    elif cmd == "list":
        rec = fs.inode(fs.root_inode)
        for nm, t, iref in fs.dirents(rec):
            sub = fs.inode(iref)
            sz = sub.get("size", 0) if sub else 0
            print(f"  {nm:30} {t:6} {sz:,}")

    elif cmd == "cat" and len(sys.argv) > 3:
        target = sys.argv[3]
        # 简单路径解析
        parts = [p for p in target.strip("/").split("/") if p]
        ref = fs.root_inode
        for part in parts:
            rec = fs.inode(ref)
            if not rec:
                print("inode 读取失败")
                return 1
            found = None
            for nm, t, iref in fs.dirents(rec):
                if nm == part:
                    found = iref
                    break
            if not found:
                print(f"找不到: {part}")
                return 1
            ref = found
        rec = fs.inode(ref)
        data = fs.read_file(rec)
        sys.stdout.buffer.write(data)
        return 0

    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
