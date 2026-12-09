# GX9 × NOVA 进度与待办（事实版）

> 2026-12-09 晚 · 只记录已确认的事实、日志与实验结果。
> 推断、假设和可行性估计不写入本文；未验证项单独列在 §5。
> 文档地图与状态见 [`docs/INDEX.md`](docs/INDEX.md)。

---

## 0. 一句话

菜单、输入隔离、刷机/救回已真机跑通；LUT 实时应用已定位到 AVIO 输出层，
但截至最后一次真机实验，**还没有任何一次写入让 LUT 真正生效**。
2026-12-09 复查把落点从“写槽”改为两个 apply 单点；先做 Flight 0 只读 `avio+0x138`。

---

## 1. 已确认的事实

### 1.1 相机与刷机

| 事实 | 证据 |
|---|---|
| 相机正常工作 | 多次真机飞行 |
| flash 是 `GX9_auto_stage1_3key.bin` | README §2 |
| 回放模式可刷项目签名包、可回滚 | 已验证两次 |
| 黑屏救回 `PLAYBACK + Q.MENU` + 插卡 | 真机 |
| 三键冷启动 `Playback + AF/AE LOCK + ↑` | 真机 |

### 1.2 菜单与输入

| 事实 | 证据 |
|---|---|
| 菜单 11 页 / 47 行 / 432 值 | `navv6-LUT` 真机 |
| 翻页、编辑、持久化、中文 | 真机 |
| 按键隔离 `SWALLOW=3`：`kswinst=3` | 真机日志 |
| 触摸隔离 `SWALLOW=3`：`kswst=0` | 2026-12-09 晚真机日志 |
| LUT 页 `Off` + 15 个 LUT，可选可存 | 真机 |

### 1.3 LUT 旧路径（已失败）

| 做法 | 真机结果 |
|---|---|
| hook builder `0x841BAFC0` | `lutcalls=0`，菜单期间不触发 |
| hook `0x8405056C` 函数入口（C） | 读卡后关机 |
| hook `0x8405056C` 函数入口（纯汇编） | 读卡中死机 |
| 直写 kind=1 槽（固定 `LUTIDX=0`，旧版） | 菜单没起来（未走到 `log_final`） |
| 旧探针扫 kind=1 前 8 槽 | `lutrb=0xFF57ECE1`、`lutfind=0xFFFFFFFF` |

### 1.4 AVIO 路径（静态 + 真机日志）

反汇编确认的调用链：

```
0x83F6FA42 / 0x83F6FB14        AVIO 输出任务（通道 0x23 / 0x22）
  -> 0x8403D77A -> 0x8403D2A6 -> 0x8403D600
     -> 0x8403E0B4 / 0x8403E042
        -> 0x8403EE68(channel, idx, aux, 1)
           -> table[idx] @ 0x86357f08（8 x u32）
              == 0 -> 0x8403EEA0（不调用 0x8403E990）
              != 0 -> 0x8405056C(channel, idx) -> 0x8403E990(image+0x14E4)
                      -> 0x8403E87E -> 0x84040D18 -> 0x84046828
                      -> 0x85EEE9FC
```

| 事实 | 证据 |
|---|---|
| AVIO 结构 `0x86357328`；`+0x13c` 传给 `0x8403EE68` 作为 idx；`+0x140` 是 aux | 反汇编 `0x8403E042` |
| `0x8405056C(channel, idx)` 的 channel=0x22/0x23 >= 9，走 kind>=9 分支，base `0x0739D888` | 反汇编 + 地址表 §2.2 |
| `0x8403EE68` 先查 `table[idx] @ 0x86357f08`；`==0` 走 `0x8403EEA0`，不调用 `0x8403E990` | 反汇编 |
| `0x8403E990` 读 section 的 unit/value/flags，调用 `0x84040D00/0D0C`，再 `0x8403E87E` | 反汇编 |
| `0x8403E87E` 在 mode != 7 时跳过签名比较 | 反汇编 |
| `0x84046828` 把节点写到 `0x85EEE9FC` | 反汇编 |

真机 `AVPROBE=1` 日志（多次）：

```
avid=0  avaux=0 或 0xFFFFFFFF
avtab=00000001/.../00000001       # 8 槽全 1
avtab2=0000000E/07/08/09/0A/0B/0C/0D
avm0=0x00000000                   # kind=0 槽 0 section mode
avm1=0xFF5FFCE1                   # kind=1 槽 0 section mode
avg=00000000/...                  # 全局表 0x85EEE9FC 全 0
d0=00000000/200001F8/00000000/8527C1F7/F35FFF5E/00000000
d1=3776FB70/8454FCBF/FF5FFCE1/96964D0F/D2ECF33B/1B2E7CF9
```

已确认：

- `avtab` 8 槽全 1。
- `avtab2` 8 个槽的模式是 `0x0E/0x07..0x0D`。
- kind=0 槽 0（`0x0738D028`）的 unit=0、section mode=0、签名非零。
- kind=1 槽 0（`0x0739D888`）的 unit=`0x3776FB70`、section mode=`0xFF5FFCE1`、签名为垃圾。
- 全局表 `0x85EEE9FC` 全 0。

### 1.5 LUTWRITE 实验

**`LUTWRITE=1`（写 kind=0 槽 0）**：

```
lw=1
lwmode=0x00000007
lwsig=0x00CD204F/0x554D63A9
lwavg=00000000/...       # 写入后全局表仍全 0
lwavm1=0xFF5FFCE1        # kind=1 槽 0 mode 未变
lwd1u=0x3776FB70         # kind=1 槽 0 unit 未变
```

- 写入 kind=0 成功（`lwmode=7`）。
- 写入后 AVIO 的全局表仍全 0。
- kind=1 槽 0 未变化。
- 用户设置手动白平衡后，退出菜单看取景，**没有 LUT 效果**。

**`LUTWRITE=2`（菜单退出后复制 kind=0 模板到 kind=1 + 写 LUT section）**：

- 卡上已就绪（`GX9LDR.BIN` 217,800 B `086a1c62…`，CFG `LUTWRITE=2`）。
- **尚未上机**。

### 1.6 2026-12-09 复查（静态 + 前序日志）

| 事实 | 证据 |
|---|---|
| `0x8403E990`（LUT apply）全段只有两个调用者 | `0x8403F31E bl`、`0x8403F7B6 b.w` |
| `0x8403E042` 在调 `0x8403EE68` 前先读 `[avio+0x138]`，`==0xFF` 时改走 `0x8403F71E` | `0x8403E048 ldrb.w` / `0x8403E04E cmp #0xFF` / `0x8403E050 beq` |
| `0x8403F71E` 用固定图像：通道 0x22 → `0x06359748`，0x23 → `0x0635B854` | `0x8403F71E` 的 r4 选择 |
| `0x8403F71E` 每次先 `0x8403F5BC`，后者把 `0x14E8/0x14EA/0x14EC`（flags/value/mode）写 0 | `0x8403F70E..0x8403F71C` |
| `channel != 0` 时 `0x8403EE68` 跳过 `table[idx]` 检查 | `0x8403EE6C movs r5,r0` + `0x8403EE78 bne` |
| stride = `0x210C`（`0x843×4`），不是 `0x20CC` | `0x840505A8/A8/AC`；地址表 §2.2 |
| LUT 段实际写入足迹到 `0x205C`（签名末），不碰 `0x2104` | `nav_lut_apply` 的字段范围 |
| nova GX80 用 `flags=0x07` 才得到完整 LUT，取景和 JPEG 都生效 | `.nova-src/developer/DEVELOPERS.md` §5.5 |

> 推论（未真机）：`avmode=0xFF5FFCE1` 若被 apply，非 7 分支会用 `0x04693244 + mode*12`
> 索引天文数字地址，必崩；相机没崩 ⇒ 当前 live 路径很可能就是 `avio+0x138 == 0xFF`
> 的备用路径。Flight 0 只读确认。

---

## 2. 当前卡上状态

| 文件 | 值 |
|---|---|
| `GX9LDR.BIN` | 217,800 B / `086a1c62…` |
| `NOVAHOLD.CFG` | `SWALLOW=3`、`LUT=0`、`LUTWRITE=2`、`AVPROBE=1` |
| `NOVALUTS.BIN` | 33,188 B，15 条表 |
| `NOVAUI.CFG` | 无 `LUT_IDX`（默认 Off） |

---

## 3. 待做：纯静态分析

| # | 任务 |
|---|---|
| S1 | 找 `0x86357f08`（table）与 `0x86357f28`（table2）的写入者 |
| S2 | 分析 `0x8403EEA0` 轻量路径的语义 |
| S3 | 分析 `0x8403E990` / `0x8403E87E` / `0x84040D18` / `0x84046828` 的完整条件 |
| S4 | 分析 `0x83F6FA42` / `0x83F6FB14` 的 AVIO 任务入口与 `0x86357328` 初始化 |
| S5 | 分析 `0x0739D888` 为什么是垃圾：谁初始化/释放它 |
| S6 | 分析 `0x8403E87E` 的 mode/signature 条件与 `0x85EEE9FC` 的写入条件 |
| S7 | 对比 GX9 section 与 S5 0xBEEF 表（研究参考） |
| S8 | 确认 `avio+0x138` 的写入者/语义（谁把它设成 0xFF 或非 0xFF） |
| S9 | 双单点钩 trampoline 设计：`0x8403F31E` + `0x8403F7B6`，预打包表、无文件 IO、serial 递增 |

## 4. 待做：需要真机

### 4.1 2026-12-09 复查后的顺序（以此为准）

| # | 任务 | 前置 | 判据 |
|---|---|---|---|
| **F0** | **Flight 0（只读）**：读 `avio+0x138`、`[0x863575D0]` 源指针、备用图像 `0x06359748/0x0635B854` 的 mode/签名 | 卡已就绪 | 确定 live 路径是 `0xFF` 还是非 `0xFF` |
| **F1** | **Flight 1（诊断写）**：只写一条路径的 section，`flags=0x07`，读回 mode/sig/`0x85EEE9FC` | F0 | apply 是否接受 section（`avg` 是否非 0） |
| **F2** | **Flight 2（正式）**：双单点钩 `0x8403F31E` + `0x8403F7B6`；预打包表、serial 递增、写后回读 | F0/F1 | 取景出现 LUT、切换/关闭跟随 |
| **F3** | **Flight 3（直出/回放）**：拍 JPEG、录视频、回放 guard | F2 | JPEG 是否烘进 LUT；回放是否双层 |
| H5 | 触摸隔离复验、AWAY 常驻、camset diff、P-1、`0x8407D030` | 非 LUT | 见对应报告 |

### 4.2 旧计划（保留为历史）

| # | 任务 | 前置 |
|---|---|---|
| H1 | ~~`LUTWRITE=2` 上机~~ → 仅在 F0 确认 `avio+0x138 != 0xFF` 时才有意义 | F0 |
| H2 | ~~如果 H1 不生效：在 `AWAY`/swap hook 期间写 kind=1~~ → 已被 F2 取代 | F0 |
| H3 | ~~找 event 0x304 触发 builder~~ → 不再需要（钩 apply 即可） | — |
| H4 | ~~读 `avtab/avtab2` 的写入者~~ → AVIO 通道会跳过该表；优先级下调 | S1 |

---

## 5. 未验证项（不作为事实）

- `0x0739D888` 是否可写、是否是 AVIO 真正使用的 image。
- `LUTWRITE=2` 是否能让 LUT 生效。
- `avtab2` 的 `0x0E` 等值是否对应 LUT 模式。
- 写 kind=1 是否会导致菜单起不来/黑屏。
- S5 的方法论是否适用于 GX9 的 kind=1 槽。

---

## 6. 安全边界

- 不要再 hook `0x8405056C` 函数入口、`0x841BAFC0`，或盲写 image 槽。
- 新写入实验前先只读；写前备份、写后读回。
- 卡载荷不持久，异常时拔卡重启。
