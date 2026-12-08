"""LZO1X decompress — 逐行移植 linux/lib/lzo/lzo1x_decompress_safe.c"""

M2_MAX_OFFSET = 0x0800
M3_MAX_OFFSET = 0x4000
MIN_ZERO_RUN_LENGTH = 4


class LzoError(Exception):
    pass


def lzo1x_decompress(inp, out_len=None):
    ip = 0
    n = len(inp)
    out = bytearray()
    state = 0
    bitstream_version = 0

    def need(k):
        if ip + k > n:
            raise LzoError(f"input overrun at {ip}")

    if n < 3:
        raise LzoError("input too short")

    # 第 58-63 行
    if n >= 5 and inp[0] == 17:
        bitstream_version = inp[1]
        ip += 2

    def copy_match(m_pos, t):
        """从 out[m_pos] 拷贝 t 字节（允许重叠）"""
        if m_pos < 0:
            raise LzoError(f"lookbehind overrun: m_pos={m_pos}")
        for k in range(t):
            out.append(out[m_pos + k])

    # 第 65-72 行
    if inp[ip] > 17:
        t = inp[ip] - 17
        ip += 1
        if t < 4:
            next_ = t
            # goto match_next
            state = next_
            t = next_
            # match_next 主体：拷贝 t 字节字面量
            need(t)
            out += inp[ip:ip + t]
            ip += t
            if ip >= n:
                return bytes(out)
            # 继续主循环
        else:
            # goto copy_literal_run（t 已是长度，不再 +3）
            need(t)
            out += inp[ip:ip + t]
            ip += t
            state = 4

    # ===== 主循环 for(;;) =====
    while True:
        if ip >= n:
            break
        t = inp[ip]
        ip += 1

        if t < 16:
            if state == 0:
                if t == 0:
                    # 长字面量跑
                    ip_last = ip
                    while ip < n and inp[ip] == 0:
                        ip += 1
                        need(1)
                    offset = ip - ip_last
                    offset = (offset << 8) - offset
                    need(1)
                    t += offset + 15 + inp[ip]
                    ip += 1
                t += 3
                # copy_literal_run
                need(t)
                out += inp[ip:ip + t]
                ip += t
                state = 4
                continue

            elif state != 4:
                next_ = t & 3
                m_pos = len(out) - 1
                m_pos -= t >> 2
                need(1)
                m_pos -= inp[ip] << 2
                ip += 1
                copy_match(m_pos, 2)
                # goto match_next
                state = next_
                t = next_
                need(t)
                out += inp[ip:ip + t]
                ip += t
                continue
            else:  # state == 4
                next_ = t & 3
                m_pos = len(out) - (1 + M2_MAX_OFFSET)
                m_pos -= t >> 2
                need(1)
                m_pos -= inp[ip] << 2
                ip += 1
                t = 3
                # fall through 到 match 拷贝
                copy_match(m_pos, t)
                state = next_
                t = next_
                need(t)
                out += inp[ip:ip + t]
                ip += t
                continue

        elif t >= 64:
            next_ = t & 3
            m_pos = len(out) - 1
            m_pos -= (t >> 2) & 7
            need(1)
            m_pos -= inp[ip] << 3
            ip += 1
            t = (t >> 5) - 1 + 2
            copy_match(m_pos, t)
            state = next_
            t = next_
            need(t)
            out += inp[ip:ip + t]
            ip += t
            continue

        elif t >= 32:
            t = (t & 31) + 2
            if t == 2:
                ip_last = ip
                while ip < n and inp[ip] == 0:
                    ip += 1
                    need(1)
                offset = ip - ip_last
                offset = (offset << 8) - offset
                need(1)
                t += offset + 31 + inp[ip]
                ip += 1
            m_pos = len(out) - 1
            need(2)
            nxt = inp[ip] | (inp[ip + 1] << 8)
            ip += 2
            m_pos -= nxt >> 2
            next_ = nxt & 3
            copy_match(m_pos, t)
            state = next_
            t = next_
            need(t)
            out += inp[ip:ip + t]
            ip += t
            continue

        else:  # t in 16..31
            need(2)
            nxt = inp[ip] | (inp[ip + 1] << 8)
            # 零串特殊路径
            if (nxt & 0xFFFC) == 0xFFFC and (t & 0xF8) == 0x18 and bitstream_version:
                need(3)
                t = (t & 7) | (inp[ip + 2] << 3)
                t += MIN_ZERO_RUN_LENGTH
                out += b"\x00" * t
                next_ = nxt & 3
                ip += 3
                state = next_
                t = next_
                need(t)
                out += inp[ip:ip + t]
                ip += t
                continue

            m_pos = len(out)
            m_pos -= (t & 8) << 11
            t = (t & 7) + 2
            if t == 2:
                ip_last = ip
                while ip < n and inp[ip] == 0:
                    ip += 1
                    need(1)
                offset = ip - ip_last
                offset = (offset << 8) - offset
                need(1)
                t += offset + 7 + inp[ip]
                ip += 1
                need(2)
                nxt = inp[ip] | (inp[ip + 1] << 8)
            ip += 2
            m_pos -= nxt >> 2
            next_ = nxt & 3
            if m_pos == len(out):
                # eof_found
                break
            m_pos -= M3_MAX_OFFSET
            copy_match(m_pos, t)
            state = next_
            t = next_
            need(t)
            out += inp[ip:ip + t]
            ip += t
            continue

    return bytes(out)
