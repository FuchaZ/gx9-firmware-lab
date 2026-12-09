# GX9 × NOVA 进度与待办（事实版）

> 2026-12-09 晚 · 只记录已确认的事实、日志与实验结果。
> 推断、假设和可行性估计不写入本文；未验证项单独列在 §5。

---

## 0. 一句话

菜单、输入隔离、刷机/救回已真机跑通；LUT 实时应用已定位到 AVIO 输出层，
但截至最后一次真机实验，**还没有任何一次写入让 LUT 真正生效**。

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

## 4. 待做：需要真机

| # | 任务 | 前置 |
|---|---|---|
| H1 | `LUTWRITE=2` 上机：退出后看取景，读 `lw2/lw2mode/lw2avg` | 卡已就绪 |
| H2 | 如果 H1 不生效：在 `AWAY`/swap hook 期间写 kind=1 | H1 |
| H3 | 如果 H1 不生效：找 event 0x304 触发 builder，让 builder 初始化 kind=1 | S5 |
| H4 | 读 `avtab/avtab2` 的写入者/语义（写测试，需先只读确认） | S1 |
| H5 | 触摸隔离复验、AWAY 常驻、camset diff、P-1、`0x8407D030` | 非 LUT |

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
